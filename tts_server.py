import os
import io
import json
import wave
import struct
import gc
import threading
from datetime import datetime
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
import numpy as np

from server.config import TTS_FALLBACK_MODEL, TTS_MODEL_PATH
from server.services.tts_store import build_tts_result

# 尝试导入 torch
try:
    import torch
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    print("警告: torch 模块未找到，将使用模拟模式")

# 尝试导入 TTS 模型
try:
    from qwen_tts import Qwen3TTSModel
    MODEL_AVAILABLE = True
except ImportError:
    MODEL_AVAILABLE = False
    print("警告: qwen_tts 模块未找到，将使用模拟模式")

app = Flask(__name__)
CORS(app)  # 启用跨域支持

# 配置
AUDIO_STORAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src', 'assets', 'audio')
ALLOWED_EXTENSIONS = {'wav', 'mp3'}

# 确保音频存储目录存在
os.makedirs(AUDIO_STORAGE_DIR, exist_ok=True)

# 全局模型实例
model = None
model_lock = threading.RLock()
last_model_error = None


def load_model():
    """加载 TTS 模型"""
    global model, last_model_error
    with model_lock:
        if not MODEL_AVAILABLE or not TORCH_AVAILABLE:
            last_model_error = "缺少 qwen_tts 或 torch 运行依赖"
            return False

        if model is not None:
            return True

        try:
            print("正在按需加载 TTS 模型，请稍候...")
            model_path = TTS_MODEL_PATH
            if not os.path.exists(model_path):
                print(f"模型路径 {model_path} 不存在，尝试使用默认配置")
                model_path = TTS_FALLBACK_MODEL

            model = Qwen3TTSModel.from_pretrained(
                model_path,
                device_map="cuda:0" if torch.cuda.is_available() else "cpu",
                dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
            )
            last_model_error = None
            print("TTS 模型加载完成！")
            return True
        except Exception as e:
            last_model_error = str(e)
            print(f"模型加载失败: {e}")
            model = None
            return False


def unload_model():
    """卸载 TTS 模型并释放 PyTorch/CUDA 缓存。"""
    global model, last_model_error
    with model_lock:
        released = model is not None
        old_model = model
        model = None
        if old_model is not None:
            del old_model
        gc.collect()

        if TORCH_AVAILABLE:
            try:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                    if hasattr(torch.cuda, "ipc_collect"):
                        torch.cuda.ipc_collect()
            except RuntimeError as error:
                print(f"清理 CUDA 缓存失败: {error}")

        last_model_error = None
        print("TTS 模型已卸载")
        return released


def model_status():
    cuda_available = bool(TORCH_AVAILABLE and torch.cuda.is_available())
    return {
        "model_loaded": model is not None,
        "model_available": MODEL_AVAILABLE,
        "torch_available": TORCH_AVAILABLE,
        "cuda_available": cuda_available,
        "device": "cuda" if cuda_available else "cpu",
        "model_path": TTS_MODEL_PATH,
        "last_error": last_model_error,
    }


def generate_silent_audio(duration=2, sample_rate=24000):
    """生成静音音频用于测试"""
    samples = int(duration * sample_rate)
    audio_data = np.zeros(samples, dtype=np.float32)
    return audio_data, sample_rate


def generate_mock_audio(text, duration=2, sample_rate=24000):
    """生成模拟音频数据（用于测试）"""
    samples = int(duration * sample_rate)
    # 生成简单的正弦波
    t = np.linspace(0, duration, samples)
    audio_data = np.sin(2 * np.pi * 440 * t) * 0.3  # 440Hz 正弦波
    audio_data = audio_data.astype(np.float32)
    return audio_data, sample_rate


def save_wav(filepath, audio_data, sample_rate):
    """使用 wave 模块保存 WAV 文件"""
    # 确保音频数据是 int16 格式
    if audio_data.dtype == np.float32 or audio_data.dtype == np.float64:
        audio_data = (audio_data * 32767).astype(np.int16)
    elif audio_data.dtype != np.int16:
        audio_data = audio_data.astype(np.int16)
    
    # 如果是单声道，添加维度
    if len(audio_data.shape) == 1:
        audio_data = audio_data.reshape(-1, 1)
    
    with wave.open(filepath, 'wb') as wav_file:
        wav_file.setnchannels(1)  # 单声道
        wav_file.setsampwidth(2)  # 16位
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data.tobytes())


def write_wav_to_buffer(audio_data, sample_rate):
    """将 WAV 数据写入内存缓冲区"""
    # 确保音频数据是 int16 格式
    if audio_data.dtype == np.float32 or audio_data.dtype == np.float64:
        audio_data = (audio_data * 32767).astype(np.int16)
    elif audio_data.dtype != np.int16:
        audio_data = audio_data.astype(np.int16)
    
    # 如果是单声道，添加维度
    if len(audio_data.shape) == 1:
        audio_data = audio_data.reshape(-1, 1)
    
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as wav_file:
        wav_file.setnchannels(1)  # 单声道
        wav_file.setsampwidth(2)  # 16位
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio_data.tobytes())
    
    buffer.seek(0)
    return buffer


@app.route('/api/tts/model/status', methods=['GET'])
def get_model_status():
    return jsonify({'success': True, 'data': model_status()})


@app.route('/api/tts/model/load', methods=['POST'])
def load_tts_model():
    if not load_model():
        return jsonify({
            'success': False,
            'error': last_model_error or 'TTS 模型加载失败',
            'data': model_status(),
        }), 503
    return jsonify({'success': True, 'data': model_status()})


@app.route('/api/tts/model/unload', methods=['POST'])
def unload_tts_model():
    released = unload_model()
    return jsonify({'success': True, 'released': released, 'data': model_status()})


@app.route('/api/tts/generate', methods=['POST'])
def generate_tts():
    """生成语音合成音频"""
    try:
        data = request.get_json()
        
        # 获取参数
        text = data.get('text', '')
        language = data.get('language', 'Chinese')
        speaker = data.get('speaker', 'Vivian')
        instruct = data.get('instruct', '')
        
        if not text:
            return jsonify({'success': False, 'error': '文本不能为空'}), 400
        
        # 生成音频；锁会让卸载请求等待当前任务完成，防止显存被提前释放。
        with model_lock:
            if model is None or not MODEL_AVAILABLE:
                return jsonify({'success': False, 'error': 'TTS 模型尚未加载，请重新进入语音生成工具'}), 409
            try:
                wavs, sr = model.generate_voice_design(
                    text=text,
                    language=language,
                    speaker=speaker,
                    instruct=instruct
                )
                audio_data = wavs[0]
                if hasattr(audio_data, 'cpu'):
                    audio_data = audio_data.cpu().numpy()
            except Exception as e:
                print(f"模型生成失败: {e}")
                return jsonify({'success': False, 'error': str(e)}), 500
        
        # 阅读器分段朗读传 persist=false，避免把每一小段写进音频库。
        persist = data.get('persist', True) is not False
        buffer = write_wav_to_buffer(audio_data, sr)
        payload = build_tts_result(
            text=text,
            language=language,
            speaker=speaker,
            instruct=instruct,
            wav_bytes=buffer.getvalue(),
            persist=persist,
            storage_dir=AUDIO_STORAGE_DIR,
            stem=secure_filename(text[:20]),
        )
        return jsonify({'success': True, 'data': payload})
        
    except Exception as e:
        print(f"生成失败: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/audio/<filename>', methods=['GET'])
def get_audio(filename):
    """获取音频文件"""
    try:
        filepath = os.path.join(AUDIO_STORAGE_DIR, secure_filename(filename))
        if not os.path.exists(filepath):
            return jsonify({'success': False, 'error': '文件不存在'}), 404
        
        return send_file(filepath, mimetype='audio/wav')
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/audio/list', methods=['GET'])
def list_audios():
    """获取音频列表"""
    try:
        files = []
        for filename in os.listdir(AUDIO_STORAGE_DIR):
            if filename.endswith('.wav') or filename.endswith('.mp3'):
                filepath = os.path.join(AUDIO_STORAGE_DIR, filename)
                stat = os.stat(filepath)
                files.append({
                    'filename': filename,
                    'name': filename.replace('.wav', '').replace('.mp3', ''),
                    'url': f'/api/audio/{filename}',
                    'size': stat.st_size,
                    'createdAt': datetime.fromtimestamp(stat.st_mtime).isoformat()
                })
        
        # 按时间倒序排列
        files.sort(key=lambda x: x['createdAt'], reverse=True)
        
        return jsonify({'success': True, 'data': files})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/audio/delete/<filename>', methods=['DELETE'])
def delete_audio(filename):
    """删除音频文件"""
    try:
        filepath = os.path.join(AUDIO_STORAGE_DIR, secure_filename(filename))
        if not os.path.exists(filepath):
            return jsonify({'success': False, 'error': '文件不存在'}), 404
        
        os.remove(filepath)
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        'success': True,
        'data': {
            'status': 'healthy',
            **model_status(),
        }
    })


@app.route('/api/tts/speakers', methods=['GET'])
def get_speakers():
    """获取支持的说话人列表"""
    # 根据 Qwen CosyVoice 支持的音色列表
    speakers = [
        {'id': 'Serena', 'name': '苏瑶 Serena', 'gender': 'female', 'language': 'Chinese'},
        {'id': 'Uncle_Fu', 'name': '福伯 Uncle Fu', 'gender': 'male', 'language': 'Chinese'},
        {'id': 'Vivian', 'name': '十三 Vivian', 'gender': 'female', 'language': 'Chinese'},
        {'id': 'Aiden', 'name': '艾登 Aiden', 'gender': 'male', 'language': 'English'},
        {'id': 'Ryan', 'name': '甜茶 Ryan', 'gender': 'male', 'language': 'English'},
        {'id': 'Ono_Anna', 'name': '小野杏 Ono Anna', 'gender': 'female', 'language': 'Japanese'},
        {'id': 'Sohee', 'name': '素熙 Sohee', 'gender': 'female', 'language': 'Korean'},
        {'id': 'Dylan', 'name': '晓东 Dylan', 'gender': 'male', 'language': 'Chinese'},
        {'id': 'Eric', 'name': '程川 Eric', 'gender': 'male', 'language': 'Chinese'},
    ]
    return jsonify({'success': True, 'data': speakers})


@app.route('/api/tts/languages', methods=['GET'])
def get_languages():
    """获取支持的语言列表"""
    languages = [
        {'code': 'Chinese', 'name': '中文'},
        {'code': 'English', 'name': 'English'},
        {'code': 'Japanese', 'name': '日本語'},
        {'code': 'Cantonese', 'name': '粤语'},
        {'code': 'Korean', 'name': '한국어'},
    ]
    return jsonify({'success': True, 'data': languages})


if __name__ == '__main__':
    # 启动 Flask 服务
    print(f"音频存储目录: {AUDIO_STORAGE_DIR}")
    print("TTS 服务启动在 http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=True)

from __future__ import annotations

from datetime import datetime

from .models import AppState, Penalty, Reward


DEFAULT_PENALTIES = [
    Penalty(
        id="penalty-dress",
        title="穿一次女装搭配",
        description="自愿选择合适、私密或安全的场合，完成一次女装搭配体验。",
        icon="👗",
    ),
    Penalty(
        id="penalty-dance",
        title="看一支跳舞视频",
        description="认真看完一支舞蹈视频，换一种节奏重新开始。",
        icon="💃",
    ),
    Penalty(
        id="penalty-fitness",
        title="健身 20 分钟",
        description="完成一组适合当前身体状态的训练，避免受伤。",
        icon="🏋️",
    ),
    Penalty(
        id="penalty-study",
        title="学习 30 分钟",
        description="选择一个明确主题，进行三十分钟无干扰学习。",
        icon="📖",
    ),
]


def create_default_state(now: datetime | None = None) -> AppState:
    current = now or datetime.now().astimezone()
    return AppState(
        updated_at=current,
        rewards=[
            Reward(
                title="悠闲喝杯咖啡",
                description="放下屏幕，认真休息二十分钟",
                icon="☕",
                cost=25,
                created_at=current,
                updated_at=current,
            ),
            Reward(
                title="看一集喜欢的剧",
                description="不带愧疚地享受一个完整故事",
                icon="🎬",
                cost=40,
                created_at=current,
                updated_at=current,
            ),
            Reward(
                title="游戏时间一小时",
                description="把这一小时留给纯粹的快乐",
                icon="🎮",
                cost=60,
                created_at=current,
                updated_at=current,
            ),
            Reward(
                title="买一本新书",
                description="为下一段探索准备一张地图",
                icon="📚",
                cost=120,
                created_at=current,
                updated_at=current,
            ),
        ],
        penalties=[penalty.model_copy(deep=True) for penalty in DEFAULT_PENALTIES],
    )

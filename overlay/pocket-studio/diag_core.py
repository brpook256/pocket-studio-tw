"""Pocket Studio TW — 階段 1 診斷包離線核心。

只包含可在無相機環境驗證的邏輯：
- 一鍵連線狀態機（藍牙喚醒 -> 加入相機 Wi-Fi -> 連 192.168.2.1 -> 監看）
- 媒體清單解析（Osmosis 協定方向的 JSON 形狀，實機欄位待階段 1 驗證）
- 下載佇列規劃（.part 暫存、已存在略過、續傳位移）

不包含任何 DUML/相機協定實作；那部分在實機診斷確認欄位後才寫。
"""
from dataclasses import dataclass, field
from enum import Enum, auto


class LinkState(Enum):
    IDLE = auto()
    BLE_WAKE = auto()       # 藍牙喚醒相機
    JOIN_WIFI = auto()      # 加入相機 SoftAP
    CONNECT = auto()        # 連 192.168.2.1 交握
    LIVE = auto()           # 監看中
    FAILED = auto()


# 一鍵連線：使用者只按一次，狀態機自己走完；失敗只給一句人話。
_TRANSITIONS = {
    (LinkState.IDLE, "press_connect"): LinkState.BLE_WAKE,
    (LinkState.BLE_WAKE, "camera_awake"): LinkState.JOIN_WIFI,
    (LinkState.BLE_WAKE, "timeout"): LinkState.FAILED,
    (LinkState.JOIN_WIFI, "joined"): LinkState.CONNECT,
    (LinkState.JOIN_WIFI, "timeout"): LinkState.FAILED,
    (LinkState.CONNECT, "handshake_ok"): LinkState.LIVE,
    (LinkState.CONNECT, "timeout"): LinkState.FAILED,
    (LinkState.LIVE, "lost"): LinkState.FAILED,
    (LinkState.FAILED, "press_connect"): LinkState.BLE_WAKE,  # 重試
    (LinkState.LIVE, "press_disconnect"): LinkState.IDLE,
}

USER_MESSAGES = {
    LinkState.BLE_WAKE: "正在喚醒相機…",
    LinkState.JOIN_WIFI: "正在連接相機 Wi-Fi…",
    LinkState.CONNECT: "正在連上相機…",
    LinkState.LIVE: "已連線",
    LinkState.FAILED: "連不上相機，請確認相機開機並靠近電腦，再按重試",
    LinkState.IDLE: "按連線開始",
}


@dataclass
class LinkMachine:
    state: LinkState = LinkState.IDLE
    history: list = field(default_factory=list)

    def send(self, event: str) -> LinkState:
        nxt = _TRANSITIONS.get((self.state, event))
        if nxt is None:
            raise ValueError(f"不合法的轉換: {self.state.name} + {event}")
        self.history.append((self.state.name, event, nxt.name))
        self.state = nxt
        return self.state

    @property
    def user_message(self) -> str:
        return USER_MESSAGES[self.state]


@dataclass
class MediaItem:
    name: str
    size: int
    duration_s: float = 0.0
    width: int = 0
    height: int = 0
    created: str = ""

    @property
    def is_video(self) -> bool:
        return self.name.lower().endswith((".mp4", ".mov"))


def parse_media_list(payload: dict) -> list[MediaItem]:
    """解析媒體清單 JSON。欄位名以 Osmosis 公開文件方向為準，
    實機回傳形狀待階段 1 診斷包確認後再鎖定。"""
    items = []
    for raw in payload.get("files", []):
        items.append(MediaItem(
            name=str(raw["name"]),
            size=int(raw.get("size", 0)),
            duration_s=float(raw.get("duration", 0) or 0),
            width=int(raw.get("width", 0) or 0),
            height=int(raw.get("height", 0) or 0),
            created=str(raw.get("created", "")),
        ))
    return items


@dataclass
class DownloadJob:
    item: MediaItem
    dest_name: str
    resume_from: int = 0
    skip: bool = False
    reason: str = ""


def plan_downloads(items: list[MediaItem], existing: dict[str, int]) -> list[DownloadJob]:
    """existing: 本機已存在檔案 name -> size。
    大小相同略過；有 .part 則從該位移續傳；否則全新下載。"""
    jobs = []
    for it in items:
        if existing.get(it.name) == it.size and it.size > 0:
            jobs.append(DownloadJob(it, it.name, skip=True, reason="已存在且大小相同"))
        elif existing.get(it.name + ".part", 0) > 0:
            jobs.append(DownloadJob(it, it.name,
                                    resume_from=existing[it.name + ".part"],
                                    reason="續傳"))
        else:
            jobs.append(DownloadJob(it, it.name, reason="全新下載"))
    return jobs


class FakeCamera:
    """假相機：模擬一鍵連線五步驟與媒體清單，供離線測試。"""

    def __init__(self, fail_at: str | None = None):
        self.fail_at = fail_at

    def run_one_click(self) -> LinkMachine:
        m = LinkMachine()
        m.send("press_connect")
        for ok_event, step in [("camera_awake", "ble"), ("joined", "wifi"),
                               ("handshake_ok", "connect")]:
            if self.fail_at == step:
                m.send("timeout")
                return m
            m.send(ok_event)
        return m

    def media_list(self) -> dict:
        return {"files": [
            {"name": "DJI_202612220001.MP4", "size": 104857600,
             "duration": 32.5, "width": 3840, "height": 2160,
             "created": "2026-12-22T10:00:00"},
            {"name": "DJI_202612220002.JPG", "size": 5242880,
             "width": 3840, "height": 2160, "created": "2026-12-22T10:01:00"},
        ]}

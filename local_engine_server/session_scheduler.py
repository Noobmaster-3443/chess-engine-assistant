import random
from typing import Any, Dict, List, Optional, Set, Tuple

VALID_PATTERNS = ("strict_alternating", "block_shuffled")
VALID_RESULTS = ("win", "loss", "draw")


def default_session_scheduler() -> Dict[str, Any]:
    state: Dict[str, Any] = {
        "enabled": False,
        "total_games": 100,
        "target_wins": 50,
        "target_losses": 50,
        "win_engine_id": "",
        "lose_engine_id": "",
        "pattern": "strict_alternating",
        "played": 0,
        "wins": 0,
        "losses": 0,
        "draws": 0,
        "current_target": "win",
        "current_game_id": "",
        "last_completed_game_id": "",
        "last_result": "",
        "last_target": "",
        "queue": [],
    }
    rebalance_state(state, force_rebuild=True)
    return state


def _safe_int(value: Any, fallback: int, minimum: int = 0, maximum: int = 10000) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return fallback
    return max(minimum, min(maximum, n))


def remaining_quotas(state: Dict[str, Any]) -> Tuple[int, int, int]:
    total = _safe_int(state.get("total_games"), 100, 0, 10000)
    played = _safe_int(state.get("played"), 0, 0, 10000)
    target_wins = _safe_int(state.get("target_wins"), 50, 0, 10000)
    target_losses = _safe_int(state.get("target_losses"), 50, 0, 10000)
    wins = _safe_int(state.get("wins"), 0, 0, 10000)
    losses = _safe_int(state.get("losses"), 0, 0, 10000)
    rem_total = max(0, total - played) if total > 0 else max(0, (target_wins - wins) + (target_losses - losses))
    rem_wins = max(0, target_wins - wins)
    rem_losses = max(0, target_losses - losses)
    return rem_wins, rem_losses, rem_total


def is_session_complete(state: Dict[str, Any]) -> bool:
    total = _safe_int(state.get("total_games"), 100, 0, 10000)
    played = _safe_int(state.get("played"), 0, 0, 10000)
    return total > 0 and played >= total


def build_schedule(
    remaining_wins: int,
    remaining_losses: int,
    pattern: str = "strict_alternating",
    last_target: Optional[str] = None,
    rng: Optional[random.Random] = None,
) -> List[str]:
    w = max(0, int(remaining_wins))
    l = max(0, int(remaining_losses))
    if w == 0 and l == 0:
        return []

    pat = pattern if pattern in VALID_PATTERNS else "strict_alternating"
    rand = rng if rng is not None else random.Random()

    if pat == "strict_alternating":
        out: List[str] = []
        prev = last_target if last_target in ("win", "loss") else None
        while w > 0 or l > 0:
            if w == 0:
                pick = "loss"
            elif l == 0:
                pick = "win"
            elif prev == "win":
                pick = "loss"
            elif prev == "loss":
                pick = "win"
            else:
                pick = "win" if w >= l else "loss"
            out.append(pick)
            if pick == "win":
                w -= 1
            else:
                l -= 1
            prev = pick
        return out

    # block_shuffled: group into small balanced blocks of size 4 (2W+2L) or 2 (1W+1L)
    out = []
    while w > 0 or l > 0:
        if w >= 2 and l >= 2:
            block = ["win", "win", "loss", "loss"]
            w -= 2
            l -= 2
        elif w >= 1 and l >= 1:
            block = ["win", "loss"]
            w -= 1
            l -= 1
        elif w > 0:
            block = ["win"] * min(2, w)
            w -= len(block)
        else:
            block = ["loss"] * min(2, l)
            l -= len(block)
        rand.shuffle(block)
        out.extend(block)
    return out


def _pick_fallback_target(state: Dict[str, Any]) -> str:
    rem_wins, rem_losses, _ = remaining_quotas(state)
    if rem_wins > rem_losses:
        return "win"
    if rem_losses > rem_wins:
        return "loss"
    last = state.get("last_target")
    if last == "win":
        return "loss"
    if last == "loss":
        return "win"
    played = _safe_int(state.get("played"), 0, 0, 10000)
    return "win" if played % 2 == 0 else "loss"


def rebalance_state(
    state: Dict[str, Any],
    force_rebuild: bool = False,
    rng: Optional[random.Random] = None,
) -> None:
    rem_wins, rem_losses, _ = remaining_quotas(state)
    pattern = state.get("pattern", "strict_alternating")
    if pattern not in VALID_PATTERNS:
        pattern = "strict_alternating"
        state["pattern"] = pattern

    queue = state.get("queue")
    valid_queue = (
        isinstance(queue, list)
        and all(item in ("win", "loss") for item in queue)
        and queue.count("win") == rem_wins
        and queue.count("loss") == rem_losses
    )

    if force_rebuild or not valid_queue:
        last = state.get("last_target") or None
        state["queue"] = build_schedule(
            rem_wins,
            rem_losses,
            pattern=pattern,
            last_target=last,
            rng=rng,
        )

    if state["queue"]:
        state["current_target"] = state["queue"][0]
    else:
        state["current_target"] = _pick_fallback_target(state)


def normalize_session_scheduler(raw: Any, valid_engine_ids: Optional[Set[str]] = None) -> Dict[str, Any]:
    state = default_session_scheduler()
    if not isinstance(raw, dict):
        return state

    state["enabled"] = bool(raw.get("enabled", False))
    state["total_games"] = _safe_int(raw.get("total_games"), 100, 0, 10000)
    state["target_wins"] = _safe_int(raw.get("target_wins"), 50, 0, 10000)
    state["target_losses"] = _safe_int(raw.get("target_losses"), 50, 0, 10000)
    pat = str(raw.get("pattern", "strict_alternating"))
    state["pattern"] = pat if pat in VALID_PATTERNS else "strict_alternating"

    win_id = str(raw.get("win_engine_id", "") or "").strip()
    lose_id = str(raw.get("lose_engine_id", "") or "").strip()
    if valid_engine_ids is not None:
        if win_id and win_id not in valid_engine_ids:
            win_id = ""
        if lose_id and lose_id not in valid_engine_ids:
            lose_id = ""
    state["win_engine_id"] = win_id
    state["lose_engine_id"] = lose_id

    state["played"] = _safe_int(raw.get("played"), 0, 0, 10000)
    state["wins"] = _safe_int(raw.get("wins"), 0, 0, 10000)
    state["losses"] = _safe_int(raw.get("losses"), 0, 0, 10000)
    state["draws"] = _safe_int(raw.get("draws"), 0, 0, 10000)
    state["current_game_id"] = str(raw.get("current_game_id", "") or "").strip()
    state["last_completed_game_id"] = str(raw.get("last_completed_game_id", "") or "").strip()
    last_res = str(raw.get("last_result", "") or "").strip().lower()
    state["last_result"] = last_res if last_res in VALID_RESULTS else ""
    last_tgt = str(raw.get("last_target", "") or "").strip().lower()
    state["last_target"] = last_tgt if last_tgt in ("win", "loss") else ""

    raw_queue = raw.get("queue")
    state["queue"] = list(raw_queue) if isinstance(raw_queue, list) else []
    rebalance_state(state, force_rebuild=False)
    return state


def apply_config_update(
    state: Dict[str, Any],
    updates: Dict[str, Any],
    valid_engine_ids: Optional[Set[str]] = None,
    rng: Optional[random.Random] = None,
) -> Dict[str, Any]:
    need_rebuild = False

    if "enabled" in updates:
        state["enabled"] = bool(updates["enabled"])

    if "total_games" in updates:
        new_total = _safe_int(updates["total_games"], state["total_games"], 0, 10000)
        if new_total != state["total_games"]:
            state["total_games"] = new_total
            need_rebuild = True

    if "target_wins" in updates:
        new_tw = _safe_int(updates["target_wins"], state["target_wins"], 0, 10000)
        if new_tw != state["target_wins"]:
            state["target_wins"] = new_tw
            need_rebuild = True

    if "target_losses" in updates:
        new_tl = _safe_int(updates["target_losses"], state["target_losses"], 0, 10000)
        if new_tl != state["target_losses"]:
            state["target_losses"] = new_tl
            need_rebuild = True

    if "pattern" in updates:
        pat = str(updates["pattern"])
        if pat in VALID_PATTERNS and pat != state["pattern"]:
            state["pattern"] = pat
            need_rebuild = True

    if "win_engine_id" in updates:
        win_id = str(updates["win_engine_id"] or "").strip()
        if valid_engine_ids is not None and win_id and win_id not in valid_engine_ids:
            win_id = ""
        state["win_engine_id"] = win_id

    if "lose_engine_id" in updates:
        lose_id = str(updates["lose_engine_id"] or "").strip()
        if valid_engine_ids is not None and lose_id and lose_id not in valid_engine_ids:
            lose_id = ""
        state["lose_engine_id"] = lose_id

    if updates.get("reset"):
        reset_session(state, rng=rng)
        return state

    rebalance_state(state, force_rebuild=need_rebuild, rng=rng)
    return state


def reset_session(state: Dict[str, Any], rng: Optional[random.Random] = None) -> Dict[str, Any]:
    state["played"] = 0
    state["wins"] = 0
    state["losses"] = 0
    state["draws"] = 0
    state["current_game_id"] = ""
    state["last_completed_game_id"] = ""
    state["last_result"] = ""
    state["last_target"] = ""
    rebalance_state(state, force_rebuild=True, rng=rng)
    return state


def start_game(state: Dict[str, Any], game_id: str = "") -> str:
    gid = str(game_id or "").strip()
    if gid:
        state["current_game_id"] = gid
    rebalance_state(state, force_rebuild=False)
    return str(state.get("current_target", "win"))


def record_game_result(
    state: Dict[str, Any],
    result: str,
    game_id: str = "",
    rng: Optional[random.Random] = None,
) -> Tuple[bool, str]:
    norm_res = str(result or "").strip().lower()
    if norm_res not in VALID_RESULTS:
        return False, "invalid_result"

    gid = str(game_id or "").strip()
    if gid and gid == state.get("last_completed_game_id"):
        return False, "duplicate"

    intended = str(state.get("current_target", "win"))
    state["last_target"] = norm_res if norm_res in ("win", "loss") else intended
    state["last_result"] = norm_res
    state["played"] = _safe_int(state.get("played"), 0, 0, 10000) + 1

    if norm_res == "win":
        state["wins"] = _safe_int(state.get("wins"), 0, 0, 10000) + 1
    elif norm_res == "loss":
        state["losses"] = _safe_int(state.get("losses"), 0, 0, 10000) + 1
    else:
        state["draws"] = _safe_int(state.get("draws"), 0, 0, 10000) + 1

    if gid:
        state["last_completed_game_id"] = gid
    state["current_game_id"] = ""

    # If the queue's front item matches the result we just recorded, pop it cleanly;
    # otherwise rebuild from remaining quotas so we rebalance smoothly.
    matched_queue = bool(
        isinstance(state.get("queue"), list)
        and state["queue"]
        and state["queue"][0] == norm_res
    )
    if matched_queue:
        state["queue"].pop(0)
        rebalance_state(state, force_rebuild=False, rng=rng)
    else:
        rebalance_state(state, force_rebuild=True, rng=rng)

    if is_session_complete(state):
        return True, "completed"
    return True, "recorded"


def select_engine_id(state: Dict[str, Any]) -> Optional[str]:
    target = state.get("current_target", "win")
    eng_id = state.get("win_engine_id") if target == "win" else state.get("lose_engine_id")
    eng_id = str(eng_id or "").strip()
    return eng_id or None


def build_public_status(state: Dict[str, Any]) -> Dict[str, Any]:
    rem_wins, rem_losses, rem_total = remaining_quotas(state)
    return {
        "enabled": bool(state.get("enabled", False)),
        "total_games": _safe_int(state.get("total_games"), 100, 0, 10000),
        "target_wins": _safe_int(state.get("target_wins"), 50, 0, 10000),
        "target_losses": _safe_int(state.get("target_losses"), 50, 0, 10000),
        "win_engine_id": str(state.get("win_engine_id", "") or ""),
        "lose_engine_id": str(state.get("lose_engine_id", "") or ""),
        "pattern": str(state.get("pattern", "strict_alternating")),
        "played": _safe_int(state.get("played"), 0, 0, 10000),
        "wins": _safe_int(state.get("wins"), 0, 0, 10000),
        "losses": _safe_int(state.get("losses"), 0, 0, 10000),
        "draws": _safe_int(state.get("draws"), 0, 0, 10000),
        "current_target": str(state.get("current_target", "win")),
        "current_game_id": str(state.get("current_game_id", "") or ""),
        "last_result": str(state.get("last_result", "") or ""),
        "remaining_wins": rem_wins,
        "remaining_losses": rem_losses,
        "remaining_games": rem_total,
        "complete": is_session_complete(state),
        "next_engine_id": select_engine_id(state) or "",
        "upcoming": list(state.get("queue", [])[:6]),
    }

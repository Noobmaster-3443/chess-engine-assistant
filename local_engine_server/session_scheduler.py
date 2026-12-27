import math
import random
from typing import Any, Dict, List, Optional, Set, Tuple

VALID_PATTERNS = (
    "natural_streaks",
    "weighted_spread",
    "block_shuffled",
    "strict_alternating",
)
VALID_RESULTS = ("win", "loss", "draw")


def _safe_int(value: Any, fallback: int, minimum: int = 0, maximum: int = 10000) -> int:
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return fallback
    return max(minimum, min(maximum, n))


def _round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def compute_targets_from_rate(total_games: int, win_rate: int) -> Tuple[int, int]:
    total = max(0, int(total_games))
    rate = max(0, min(100, int(win_rate)))
    wins = max(0, min(total, _round_half_up(total * rate / 100.0)))
    losses = total - wins
    return wins, losses


def compute_rate_from_targets(total_games: int, target_wins: int) -> int:
    if total_games <= 0:
        return 50
    return max(0, min(100, _round_half_up(target_wins * 100.0 / total_games)))


def default_session_scheduler() -> Dict[str, Any]:
    state: Dict[str, Any] = {
        "enabled": False,
        "total_games": 100,
        "win_rate": 50,
        "target_wins": 50,
        "target_losses": 50,
        "win_engine_id": "",
        "lose_engine_id": "",
        "pattern": "natural_streaks",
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


def remaining_quotas(state: Dict[str, Any]) -> Tuple[int, int, int]:
    total = _safe_int(state.get("total_games"), 100, 0, 10000)
    played = _safe_int(state.get("played"), 0, 0, 10000)
    target_wins = _safe_int(state.get("target_wins"), 50, 0, 10000)
    target_losses = _safe_int(state.get("target_losses"), 50, 0, 10000)
    wins = _safe_int(state.get("wins"), 0, 0, 10000)
    losses = _safe_int(state.get("losses"), 0, 0, 10000)
    queue = state.get("queue")
    queue_items_ok = isinstance(queue, list) and all(item in ("win", "loss") for item in queue)
    rem_total = (
        max(0, total - played)
        if total > 0
        else (len(queue) if queue_items_ok else max(0, (target_wins - wins) + (target_losses - losses)))
    )
    if queue_items_ok and len(queue) == rem_total:
        rem_wins = queue.count("win")
        rem_losses = queue.count("loss")
    elif played == 0 and total > 0 and target_wins + target_losses == total:
        rem_wins = target_wins
        rem_losses = target_losses
    elif total > 0:
        rem_wins = max(0, min(rem_total, _round_half_up(rem_total * (target_wins / total))))
        rem_losses = rem_total - rem_wins
    else:
        rem_wins = max(0, target_wins - wins)
        rem_losses = max(0, target_losses - losses)
    return rem_wins, rem_losses, rem_total


def is_session_complete(state: Dict[str, Any]) -> bool:
    total = _safe_int(state.get("total_games"), 100, 0, 10000)
    played = _safe_int(state.get("played"), 0, 0, 10000)
    return total > 0 and played >= total


def _build_strict_alternating(w: int, l: int, last_target: Optional[str]) -> List[str]:
    total = w + l
    if w == 0:
        return ["loss"] * l
    if l == 0:
        return ["win"] * w

    # Exact equal counts -> pure W-L-W-L alternation
    if w == l:
        out: List[str] = []
        pick = "loss" if last_target == "win" else "win"
        for _ in range(total):
            out.append(pick)
            pick = "loss" if pick == "win" else "win"
        return out

    # Uneven counts -> clean Bresenham distribution so extra W/L spread evenly
    # without dumping runs at either the start or the end.
    out = []
    acc = 0.0 if last_target != "win" else -0.5
    ratio = w / total
    rem_w, rem_l = w, l
    for _ in range(total):
        if rem_w == 0:
            pick = "loss"
        elif rem_l == 0:
            pick = "win"
        else:
            acc += ratio
            if acc >= 0.5:
                pick = "win"
                acc -= 1.0
            else:
                pick = "loss"
        out.append(pick)
        if pick == "win":
            rem_w -= 1
        else:
            rem_l -= 1
    return out


def _build_weighted_spread(w: int, l: int, last_target: Optional[str], rand: random.Random) -> List[str]:
    total = w + l
    if w == 0:
        return ["loss"] * l
    if l == 0:
        return ["win"] * w

    # Bresenham/error-diffusion pacing with subtle jitter so even 50/50 avoids
    # rigid W-L-W-L while keeping the running ratio tightly balanced.
    target_ratio = w / total
    balance = rand.uniform(-0.3, 0.3)
    if last_target == "win":
        balance -= 0.2
    elif last_target == "loss":
        balance += 0.2

    out: List[str] = []
    for _ in range(total):
        if w == 0:
            pick = "loss"
        elif l == 0:
            pick = "win"
        else:
            balance += target_ratio + rand.uniform(-0.22, 0.22)
            if balance >= 0.5:
                pick = "win"
                balance -= 1.0
            else:
                pick = "loss"
        out.append(pick)
        if pick == "win":
            w -= 1
        else:
            l -= 1
    return out


def _build_block_shuffled(w: int, l: int, rand: random.Random) -> List[str]:
    out: List[str] = []
    while w > 0 or l > 0:
        total = w + l
        block_size = min(total, rand.choice((4, 4, 5, 6)) if total >= 6 else total)
        # Proportional win count inside this small block
        bw = _round_half_up(block_size * (w / total))
        bw = max(0, min(w, block_size, bw))
        bl = block_size - bw
        if bl > l:
            bl = l
            bw = block_size - bl
        block = (["win"] * bw) + (["loss"] * bl)
        rand.shuffle(block)
        out.extend(block)
        w -= bw
        l -= bl
    return out


def _build_natural_streaks(w: int, l: int, last_target: Optional[str], rand: random.Random) -> List[str]:
    """Generate human-like alternating variable streaks (1-3, rare 4 for skewed ratios)."""
    total_init = w + l
    if w == 0:
        return ["loss"] * l
    if l == 0:
        return ["win"] * w

    target_ratio = w / total_init
    out: List[str] = []
    if last_target == "win":
        side = "loss"
    elif last_target == "loss":
        side = "win"
    else:
        side = "win" if (w > l or (w == l and rand.random() < 0.5)) else "loss"

    while w > 0 or l > 0:
        if w == 0:
            out.extend(["loss"] * l)
            break
        if l == 0:
            out.extend(["win"] * w)
            break

        avail = w if side == "win" else l
        other = l if side == "win" else w
        side_ratio = target_ratio if side == "win" else (1.0 - target_ratio)

        # Streak length adapts smoothly to target ratio AND remaining ratio
        rem_ratio = avail / (avail + other)
        eff_ratio = (side_ratio + rem_ratio) / 2.0
        if eff_ratio >= 0.72:
            streak_choices = (2, 2, 3, 3, 4)
        elif eff_ratio >= 0.58:
            streak_choices = (1, 2, 2, 3)
        elif eff_ratio <= 0.30:
            streak_choices = (1, 1, 1, 2)
        else:
            streak_choices = (1, 1, 2, 2, 3)

        streak = min(avail, rand.choice(streak_choices))
        # Avoid consuming the whole side too early when the other side still has several games
        if avail - streak == 0 and other >= 3 and avail >= 2:
            streak = avail - 1

        out.extend([side] * streak)
        if side == "win":
            w -= streak
        else:
            l -= streak
        side = "loss" if side == "win" else "win"

    return out


def build_schedule(
    remaining_wins: int,
    remaining_losses: int,
    pattern: str = "natural_streaks",
    last_target: Optional[str] = None,
    rng: Optional[random.Random] = None,
) -> List[str]:
    w = max(0, int(remaining_wins))
    l = max(0, int(remaining_losses))
    if w == 0 and l == 0:
        return []

    pat = pattern if pattern in VALID_PATTERNS else "natural_streaks"
    rand = rng if rng is not None else random.Random()

    if pat == "strict_alternating":
        return _build_strict_alternating(w, l, last_target)
    if pat == "weighted_spread":
        return _build_weighted_spread(w, l, last_target, rand)
    if pat == "block_shuffled":
        return _build_block_shuffled(w, l, rand)
    return _build_natural_streaks(w, l, last_target, rand)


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
    counts_changed: bool = False,
) -> None:
    total = _safe_int(state.get("total_games"), 100, 0, 10000)
    played = _safe_int(state.get("played"), 0, 0, 10000)
    target_wins = _safe_int(state.get("target_wins"), 50, 0, 10000)
    target_losses = _safe_int(state.get("target_losses"), 50, 0, 10000)
    wins = _safe_int(state.get("wins"), 0, 0, 10000)
    losses = _safe_int(state.get("losses"), 0, 0, 10000)
    pattern = state.get("pattern", "natural_streaks")
    if pattern not in VALID_PATTERNS:
        pattern = "natural_streaks"
        state["pattern"] = pattern

    queue = state.get("queue")
    queue_items_ok = isinstance(queue, list) and all(item in ("win", "loss") for item in queue)
    rem_total = max(0, total - played) if total > 0 else (len(queue) if queue_items_ok else 0)
    valid_queue = queue_items_ok and len(queue) == rem_total

    if force_rebuild or not valid_queue:
        if rem_total == 0:
            rem_wins, rem_losses = 0, 0
        elif played == 0 and total > 0 and target_wins + target_losses == total:
            rem_wins, rem_losses = target_wins, target_losses
        elif not counts_changed and valid_queue:
            rem_wins = queue.count("win")
            rem_losses = queue.count("loss")
        elif total > 0:
            rem_wins = max(0, min(rem_total, _round_half_up(rem_total * (target_wins / total))))
            rem_losses = rem_total - rem_wins
        else:
            rem_wins = max(0, target_wins - wins)
            rem_losses = max(0, target_losses - losses)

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
    if "win_rate" in raw:
        state["win_rate"] = _safe_int(raw.get("win_rate"), 50, 0, 100)
    else:
        state["win_rate"] = compute_rate_from_targets(state["total_games"], state["target_wins"])

    pat = str(raw.get("pattern", "natural_streaks"))
    state["pattern"] = pat if pat in VALID_PATTERNS else "natural_streaks"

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
    need_rebuild = bool(updates.get("shuffle", False))

    if "enabled" in updates:
        state["enabled"] = bool(updates["enabled"])

    prev_total = _safe_int(state.get("total_games"), 100, 0, 10000)
    prev_rate = _safe_int(
        state.get("win_rate"),
        compute_rate_from_targets(prev_total, _safe_int(state.get("target_wins"), 50, 0, 10000)),
        0,
        100,
    )
    prev_tw = _safe_int(state.get("target_wins"), 50, 0, 10000)
    prev_tl = _safe_int(state.get("target_losses"), 50, 0, 10000)

    total_changed = False
    if "total_games" in updates:
        new_total = _safe_int(updates["total_games"], prev_total, 0, 10000)
        if new_total != prev_total:
            state["total_games"] = new_total
            total_changed = True
            need_rebuild = True
    cur_total = _safe_int(state.get("total_games"), 100, 0, 10000)

    rate_changed = False
    if "win_rate" in updates:
        new_rate = _safe_int(updates["win_rate"], prev_rate, 0, 100)
        if new_rate != prev_rate:
            state["win_rate"] = new_rate
            rate_changed = True
            need_rebuild = True
    else:
        state["win_rate"] = prev_rate

    has_explicit_wins = "target_wins" in updates
    has_explicit_losses = "target_losses" in updates
    explicit_wins_val = _safe_int(updates["target_wins"], prev_tw, 0, 10000) if has_explicit_wins else prev_tw
    explicit_losses_val = _safe_int(updates["target_losses"], prev_tl, 0, 10000) if has_explicit_losses else prev_tl
    wins_actually_changed = has_explicit_wins and explicit_wins_val != prev_tw
    losses_actually_changed = has_explicit_losses and explicit_losses_val != prev_tl

    # Priority:
    # 1. If win_rate or total_games changed (and user didn't simultaneously edit wins/losses),
    #    auto-calculate target_wins / target_losses from total_games * win_rate%.
    # 2. If user edited target_wins directly -> sync target_losses and win_rate.
    # 3. If user edited target_losses directly -> sync target_wins and win_rate.
    if (rate_changed or total_changed) and not (wins_actually_changed or losses_actually_changed):
        tw, tl = compute_targets_from_rate(cur_total, state["win_rate"])
        state["target_wins"] = tw
        state["target_losses"] = tl
        need_rebuild = True
    elif wins_actually_changed and not losses_actually_changed:
        tw = max(0, min(cur_total, explicit_wins_val)) if cur_total > 0 else explicit_wins_val
        tl = max(0, cur_total - tw) if cur_total > 0 else explicit_losses_val
        state["target_wins"] = tw
        state["target_losses"] = tl
        state["win_rate"] = compute_rate_from_targets(cur_total, tw)
        need_rebuild = True
    elif losses_actually_changed and not wins_actually_changed:
        tl = max(0, min(cur_total, explicit_losses_val)) if cur_total > 0 else explicit_losses_val
        tw = max(0, cur_total - tl) if cur_total > 0 else explicit_wins_val
        state["target_wins"] = tw
        state["target_losses"] = tl
        state["win_rate"] = compute_rate_from_targets(cur_total, tw)
        need_rebuild = True
    elif wins_actually_changed and losses_actually_changed:
        state["target_wins"] = explicit_wins_val
        state["target_losses"] = explicit_losses_val
        if cur_total > 0 and explicit_wins_val + explicit_losses_val != cur_total:
            state["total_games"] = explicit_wins_val + explicit_losses_val
            cur_total = state["total_games"]
        state["win_rate"] = compute_rate_from_targets(cur_total, explicit_wins_val)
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

    counts_changed = total_changed or rate_changed or wins_actually_changed or losses_actually_changed
    rebalance_state(state, force_rebuild=need_rebuild, rng=rng, counts_changed=counts_changed)
    return state


def shuffle_remaining(state: Dict[str, Any], rng: Optional[random.Random] = None) -> Dict[str, Any]:
    rebalance_state(state, force_rebuild=True, rng=rng)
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
    state["last_target"] = intended if intended in ("win", "loss") else ""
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

    # Strict queue: always advance to the next scheduled slot regardless of actual result (win/loss/draw)
    if isinstance(state.get("queue"), list) and state["queue"]:
        state["queue"].pop(0)
    rebalance_state(state, force_rebuild=False, rng=rng)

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
    total = _safe_int(state.get("total_games"), 100, 0, 10000)
    tw = _safe_int(state.get("target_wins"), 50, 0, 10000)
    win_rate = _safe_int(state.get("win_rate"), compute_rate_from_targets(total, tw), 0, 100)
    return {
        "enabled": bool(state.get("enabled", False)),
        "total_games": total,
        "win_rate": win_rate,
        "target_wins": tw,
        "target_losses": _safe_int(state.get("target_losses"), 50, 0, 10000),
        "win_engine_id": str(state.get("win_engine_id", "") or ""),
        "lose_engine_id": str(state.get("lose_engine_id", "") or ""),
        "pattern": str(state.get("pattern", "natural_streaks")),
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
        "upcoming": list(state.get("queue", [])[:16]),
    }

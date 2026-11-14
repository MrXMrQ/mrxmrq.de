"""Blackjack in the Gamecenter: one player against the house, everything decided on the server.

A hand is a small state machine kept in `bj_hands.state` (db.py, migration 13); the browser sends
a bet or an action, never a card. The rules (docs/gamecenter.md, "Blackjack"):

- six decks, shuffled fresh for every hand (nothing to count), cards drawn with SystemRandom;
- the dealer stands on every 17 (also a soft one) and peeks for blackjack under an ace or a ten;
- blackjack pays 3:2, a win 1:1, a tie (push) gives the bet back;
- double on any first two cards (also after a split), for one more card;
- split two cards of the same value, up to four hands; split aces get one card each and can't
  be split again; 21 on a split hand is no blackjack;
- insurance (half the bet, pays 2:1) when the dealer shows an ace.

With basic strategy the house keeps about 0.4 % of the bets (scripts/blackjack-sim.py). Coins are
play money only, like the slot machines'.
"""

import random

RANKS = "A23456789TJQK"
SUITS = "SHDC"  # spades, hearts, diamonds, clubs
DECKS = 6
BETS_STEP = 10  # every chip is a multiple of 10: 3:2 and the half for insurance stay whole coins
MIN_BET = 10
MAX_BET = 20_000
CHIPS = (10, 20, 50, 100, 150, 200, 500, 1000, 1500)
MAX_HANDS = 4

_random = random.SystemRandom()


def shoe(rng: random.Random = _random) -> list[str]:
    cards = [r + s for r in RANKS for s in SUITS] * DECKS
    rng.shuffle(cards)
    return cards


def points(card: str) -> int:
    r = card[0]
    if r == "A":
        return 11
    if r in "TJQK":
        return 10
    return int(r)


def total(cards: list[str]) -> tuple[int, bool]:
    """The best total of a hand and whether it is soft (an ace still counting 11)."""
    value = sum(points(c) for c in cards)
    aces = sum(1 for c in cards if c[0] == "A")
    while value > 21 and aces:
        value -= 10
        aces -= 1
    return value, aces > 0


def natural(cards: list[str]) -> bool:
    return len(cards) == 2 and total(cards)[0] == 21


def _draw(state: dict) -> str:
    return state["shoe"].pop()


def _hand(cards: list[str], bet: int, split: bool = False, aces: bool = False) -> dict:
    return {"cards": cards, "bet": bet, "doubled": False, "split": split, "aces": aces, "done": False}


def deal(bet: int, rng: random.Random = _random) -> dict:
    """A new hand: two cards each (the dealer's second face down) and what happens at once."""
    state = {"shoe": shoe(rng), "dealer": [], "hands": [], "active": 0, "insurance": None, "phase": "player"}
    cards = [_draw(state), _draw(state), _draw(state), _draw(state)]
    state["hands"].append(_hand([cards[0], cards[2]], bet))
    state["dealer"] = [cards[1], cards[3]]
    if state["dealer"][0][0] == "A":
        state["phase"] = "insurance"
        return state
    _after_peek(state)
    return state


def _after_peek(state: dict) -> None:
    """The dealer looks under an ace or a ten: a blackjack ends the hand at once; so does the
    player's own blackjack; otherwise the player acts."""
    if natural(state["dealer"]) or natural(state["hands"][0]["cards"]):
        state["hands"][0]["done"] = True
        _finish(state)
    else:
        state["phase"] = "player"
        _settle_active(state)


def actions(state: dict, balance: int) -> list[str]:
    """What the player may do now (`balance` decides what more can be put on the table)."""
    if state["phase"] == "insurance":
        bet = state["hands"][0]["bet"]
        return (["insure"] if balance >= bet // 2 else []) + ["no-insure"]
    if state["phase"] != "player":
        return []
    hand = state["hands"][state["active"]]
    out = ["hit", "stand"]
    if len(hand["cards"]) == 2 and not hand["aces"] and balance >= hand["bet"]:
        out.append("double")
    if (
        len(hand["cards"]) == 2 and points(hand["cards"][0]) == points(hand["cards"][1])
        and len(state["hands"]) < MAX_HANDS and not hand["aces"] and balance >= hand["bet"]
    ):
        out.append("split")
    return out


def cost(state: dict, action: str) -> int:
    """Coins the action puts on the table (taken before it is applied)."""
    if action == "insure":
        return state["hands"][0]["bet"] // 2
    if action in ("double", "split"):
        return state["hands"][state["active"]]["bet"]
    return 0


def apply(state: dict, action: str) -> None:
    """Plays an allowed action (see actions()); the dealer plays and the hand is settled when the
    player is done."""
    if state["phase"] == "insurance":
        state["insurance"] = cost(state, "insure") if action == "insure" else 0
        _after_peek(state)
        return
    hand = state["hands"][state["active"]]
    if action == "hit":
        hand["cards"].append(_draw(state))
        if total(hand["cards"])[0] >= 21:
            hand["done"] = True
    elif action == "stand":
        hand["done"] = True
    elif action == "double":
        hand["bet"] *= 2
        hand["doubled"] = True
        hand["cards"].append(_draw(state))
        hand["done"] = True
    elif action == "split":
        aces = hand["cards"][0][0] == "A"
        second = _hand([hand["cards"][1]], hand["bet"], split=True, aces=aces)
        hand.update(cards=[hand["cards"][0]], split=True, aces=aces)
        state["hands"].insert(state["active"] + 1, second)
        hand["cards"].append(_draw(state))
    else:
        raise ValueError(action)
    _settle_active(state)


def _settle_active(state: dict) -> None:
    """Moves on to the next hand that still needs the player; split aces and 21 play themselves."""
    while state["active"] < len(state["hands"]):
        hand = state["hands"][state["active"]]
        if len(hand["cards"]) == 1:  # the second half of a split gets its card when its turn comes
            hand["cards"].append(_draw(state))
        if hand["aces"] or total(hand["cards"])[0] >= 21:
            hand["done"] = True
        if not hand["done"]:
            return
        state["active"] += 1
    _finish(state)


def _finish(state: dict) -> None:
    """The dealer plays (unless every hand is lost already) and every hand is paid."""
    state["phase"] = "done"
    state["active"] = min(state["active"], len(state["hands"]) - 1)
    dealer = state["dealer"]
    dealer_bj = natural(dealer)
    alone = len(state["hands"]) == 1 and not state["hands"][0]["split"]
    player_bj = alone and natural(state["hands"][0]["cards"])
    live = [h for h in state["hands"] if total(h["cards"])[0] <= 21]
    if live and not dealer_bj and not player_bj:
        while total(dealer)[0] < 17:
            dealer.append(_draw(state))
    d = total(dealer)[0]
    for hand in state["hands"]:
        p = total(hand["cards"])[0]
        bet = hand["bet"]
        if alone and player_bj and not dealer_bj:
            hand["result"], hand["payout"] = "blackjack", bet * 5 // 2
        elif alone and player_bj:
            hand["result"], hand["payout"] = "push", bet
        elif dealer_bj:
            hand["result"], hand["payout"] = "lose", 0
        elif p > 21:
            hand["result"], hand["payout"] = "bust", 0
        elif d > 21 or p > d:
            hand["result"], hand["payout"] = "win", bet * 2
        elif p == d:
            hand["result"], hand["payout"] = "push", bet
        else:
            hand["result"], hand["payout"] = "lose", 0
    state["insurancePay"] = state["insurance"] * 3 if state["insurance"] and dealer_bj else 0


def staked(state: dict) -> int:
    return sum(h["bet"] for h in state["hands"]) + (state["insurance"] or 0)


def payout(state: dict) -> int:
    return sum(h.get("payout", 0) for h in state["hands"]) + state.get("insurancePay", 0)


def label(state: dict) -> str:
    """One word for the list of hands: blackjack, win, push or lose (by what came back)."""
    if any(h.get("result") == "blackjack" for h in state["hands"]):
        return "blackjack"
    back, put = payout(state), staked(state)
    return "win" if back > put else "push" if back == put else "lose"


def view(state: dict) -> dict:
    """What the browser may see: never the shoe, the hole card only once the hand is over."""
    done = state["phase"] == "done"
    dealer = state["dealer"] if done else [state["dealer"][0], None]
    shown = [c for c in dealer if c]
    out = {
        "phase": state["phase"],
        "dealer": dealer,
        "dealerTotal": total(shown)[0],
        "dealerSoft": total(shown)[1],
        "hands": [
            {
                "cards": h["cards"], "bet": h["bet"], "doubled": h["doubled"], "split": h["split"],
                "total": total(h["cards"])[0], "soft": total(h["cards"])[1], "done": h["done"],
                **({"result": h["result"], "payout": h["payout"]} if done else {}),
            }
            for h in state["hands"]
        ],
        "active": state["active"],
        "insurance": state["insurance"],
    }
    if done:
        out["insurancePay"] = state.get("insurancePay", 0)
        out["dealerBlackjack"] = natural(state["dealer"])
    return out


def check_bet(bet: int) -> str | None:
    """Why a bet is not allowed, or None."""
    if bet < MIN_BET or bet > MAX_BET:
        return f"Setze zwischen {MIN_BET} und {MAX_BET:,} Coins.".replace(",", ".")
    if bet % BETS_STEP:
        return f"Der Einsatz muss durch {BETS_STEP} teilbar sein."
    return None


# the house edge per hand with basic strategy (scripts/blackjack-sim.py, 1.8 million hands: 0.43 %)
EDGE = 0.0043


def table() -> dict:
    return {
        "chips": list(CHIPS), "min": MIN_BET, "max": MAX_BET, "step": BETS_STEP, "decks": DECKS,
        "maxHands": MAX_HANDS, "edge": EDGE,
    }

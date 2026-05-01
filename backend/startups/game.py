from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
import random
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field


class Company(BaseModel):
    id: str
    name: str
    short_name: str
    color: str
    count: int


COMPANIES: list[Company] = [
    Company(id="octo", name="Octo Coffee", short_name="OCT", color="#f97316", count=5),
    Company(id="moon", name="Moon Base", short_name="MOO", color="#64748b", count=6),
    Company(id="leaf", name="Leaf Lab", short_name="LEA", color="#16a34a", count=7),
    Company(id="bolt", name="Bolt Works", short_name="BOL", color="#eab308", count=8),
    Company(id="wave", name="Wave Net", short_name="WAV", color="#0ea5e9", count=9),
    Company(id="pixel", name="Pixel Port", short_name="PIX", color="#a855f7", count=10),
]

COMPANY_BY_ID = {company.id: company for company in COMPANIES}


class Phase(StrEnum):
    TAKE = "take"
    PLAY = "play"
    FINISHED = "finished"


class Card(BaseModel):
    id: str
    company_id: str


class MarketEntry(BaseModel):
    id: str
    card: Card
    chips: int = 0


class Player(BaseModel):
    id: str
    name: str
    hand: list[Card] = Field(default_factory=list)
    portfolio: list[Card] = Field(default_factory=list)
    chip1: int = 10
    chip3: int = 0
    points: int = 0


class SettlementCompany(BaseModel):
    company_id: str
    majority_player_id: str | None
    tied: bool
    share_counts: dict[str, int]
    payments: dict[str, int]


class Settlement(BaseModel):
    companies: list[SettlementCompany]
    scores: dict[str, int]
    winner_id: str
    tiebreak: str


class GameState(BaseModel):
    id: str
    seed: int | None = None
    player_names: list[str]
    deck: list[Card]
    removed_cards: list[Card]
    market: list[MarketEntry] = Field(default_factory=list)
    players: list[Player]
    current_player_index: int = 0
    phase: Phase = Phase.TAKE
    anti_monopoly: dict[str, str | None] = Field(default_factory=dict)
    turn_taken_from_market_company: str | None = None
    last_actor_id: str | None = None
    settlement: Settlement | None = None
    log: list[str] = Field(default_factory=list)


class PublicPlayer(BaseModel):
    id: str
    name: str
    hand_count: int
    hand: list[Card] | None
    portfolio: list[Card]
    portfolio_counts: dict[str, int]
    chip1: int
    chip3: int
    points: int
    score: int


class GameView(BaseModel):
    id: str
    seed: int | None
    companies: list[Company]
    deck_count: int
    removed_count: int
    market: list[MarketEntry]
    players: list[PublicPlayer]
    current_player_id: str
    current_player_index: int
    phase: Phase
    anti_monopoly: dict[str, str | None]
    legal_actions: dict[str, object]
    last_actor_id: str | None
    settlement: Settlement | None
    log: list[str]


@dataclass
class GameStore:
    games: dict[str, GameState]

    def add(self, game: GameState) -> GameState:
        self.games[game.id] = game
        return game

    def get(self, game_id: str) -> GameState:
        try:
            return self.games[game_id]
        except KeyError as exc:
            raise GameError("Game not found.") from exc


class GameError(ValueError):
    pass


def new_store() -> GameStore:
    return GameStore(games={})


def create_game(player_names: list[str], seed: int | None = None) -> GameState:
    cleaned_names = [name.strip() for name in player_names if name.strip()]
    if not 3 <= len(cleaned_names) <= 7:
        raise GameError("Startups supports 3 to 7 players.")

    rng = random.Random(seed)
    deck = build_deck()
    rng.shuffle(deck)
    removed_cards = [deck.pop() for _ in range(5)]

    players = [
        Player(id=f"p{index + 1}", name=name)
        for index, name in enumerate(cleaned_names)
    ]
    for _ in range(3):
        for player in players:
            player.hand.append(deck.pop())

    game = GameState(
        id=str(uuid4()),
        seed=seed,
        player_names=cleaned_names,
        deck=deck,
        removed_cards=removed_cards,
        players=players,
        anti_monopoly={company.id: None for company in COMPANIES},
        log=[f"Created a {len(players)} player game."],
    )
    update_anti_monopoly(game)
    return game


def restart_game(game: GameState) -> GameState:
    return create_game(game.player_names, game.seed)


def build_deck() -> list[Card]:
    cards: list[Card] = []
    for company in COMPANIES:
        for number in range(1, company.count + 1):
            cards.append(Card(id=f"{company.id}-{number}", company_id=company.id))
    return cards


def draw_deck(game: GameState, player_id: str) -> GameState:
    require_phase(game, Phase.TAKE)
    player = require_current_player(game, player_id)
    payable_entries = [
        entry
        for entry in game.market
        if game.anti_monopoly.get(entry.card.company_id) != player.id
    ]
    if player.chip1 < len(payable_entries):
        raise GameError("Not enough 1-value capital chips to draw from the deck.")
    if not game.deck:
        raise GameError("The deck is empty.")

    for entry in payable_entries:
        entry.chips += 1
    player.chip1 -= len(payable_entries)
    card = game.deck.pop()
    player.hand.append(card)
    game.phase = Phase.PLAY
    game.turn_taken_from_market_company = None
    game.last_actor_id = player.id
    game.log.append(f"{player.name} drew from the deck.")
    return game


def take_market(game: GameState, player_id: str, market_entry_id: str) -> GameState:
    require_phase(game, Phase.TAKE)
    player = require_current_player(game, player_id)
    entry = next((item for item in game.market if item.id == market_entry_id), None)
    if entry is None:
        raise GameError("Market card not found.")
    if game.anti_monopoly.get(entry.card.company_id) == player.id:
        raise GameError("Anti-Monopoly holders cannot take that company's market shares.")

    game.market.remove(entry)
    player.hand.append(entry.card)
    player.chip1 += entry.chips
    game.phase = Phase.PLAY
    game.turn_taken_from_market_company = entry.card.company_id
    game.last_actor_id = player.id
    game.log.append(f"{player.name} took {company_name(entry.card.company_id)} from the market.")
    return game


def play_card(
    game: GameState,
    player_id: str,
    card_id: str,
    destination: Literal["portfolio", "market"],
) -> GameState:
    require_phase(game, Phase.PLAY)
    player = require_current_player(game, player_id)
    card = next((item for item in player.hand if item.id == card_id), None)
    if card is None:
        raise GameError("Card not found in the current player's hand.")
    if destination == "market" and card.company_id == game.turn_taken_from_market_company:
        raise GameError("You cannot return the same company to the market after taking it.")

    player.hand.remove(card)
    if destination == "portfolio":
        player.portfolio.append(card)
        game.log.append(f"{player.name} invested in {company_name(card.company_id)}.")
        update_anti_monopoly(game)
    elif destination == "market":
        game.market.append(MarketEntry(id=f"m{uuid4().hex[:10]}", card=card))
        game.log.append(f"{player.name} placed {company_name(card.company_id)} in the market.")
    else:
        raise GameError("Unknown destination.")

    game.last_actor_id = player.id
    if not game.deck:
        finish_game(game)
    else:
        game.phase = Phase.TAKE
        game.turn_taken_from_market_company = None
        game.current_player_index = (game.current_player_index + 1) % len(game.players)
    return game


def finish_game(game: GameState) -> None:
    for player in game.players:
        player.portfolio.extend(player.hand)
        player.hand = []
    update_anti_monopoly(game)

    settlement_companies: list[SettlementCompany] = []
    for company in COMPANIES:
        counts = {
            player.id: count_company(player.portfolio, company.id)
            for player in game.players
        }
        max_count = max(counts.values())
        leaders = [player_id for player_id, count in counts.items() if count == max_count and count > 0]
        tied = len(leaders) != 1
        majority_id = leaders[0] if len(leaders) == 1 else None
        payments: dict[str, int] = {}

        if majority_id is not None:
            majority = get_player(game, majority_id)
            for player in game.players:
                if player.id == majority_id:
                    continue
                owed = counts[player.id]
                if owed <= 0:
                    continue
                payments[player.id] = owed
                pay_company_debt(player, majority, owed)

        settlement_companies.append(
            SettlementCompany(
                company_id=company.id,
                majority_player_id=majority_id,
                tied=tied,
                share_counts=counts,
                payments=payments,
            )
        )

    scores = {player.id: player_score(player) for player in game.players}
    winner = choose_winner(game, scores)
    game.phase = Phase.FINISHED
    game.settlement = Settlement(
        companies=settlement_companies,
        scores=scores,
        winner_id=winner.id,
        tiebreak=describe_tiebreak(game, scores, winner.id),
    )
    game.log.append(f"Game finished. {winner.name} wins.")


def pay_company_debt(payer: Player, receiver: Player, owed: int) -> None:
    for _ in range(owed):
        if payer.chip3 > 0:
            payer.chip3 -= 1
            receiver.chip3 += 1
        else:
            payer.points -= 3
            receiver.points += 3


def choose_winner(game: GameState, scores: dict[str, int]) -> Player:
    highest_score = max(scores.values())
    score_leaders = [player for player in game.players if scores[player.id] == highest_score]
    if len(score_leaders) == 1:
        return score_leaders[0]

    highest_chip3 = max(player.chip3 for player in score_leaders)
    chip_leaders = [player for player in score_leaders if player.chip3 == highest_chip3]
    if len(chip_leaders) == 1:
        return chip_leaders[0]

    last_actor = get_player(game, game.last_actor_id) if game.last_actor_id else None
    if last_actor in chip_leaders:
        return last_actor
    return chip_leaders[0]


def describe_tiebreak(game: GameState, scores: dict[str, int], winner_id: str) -> str:
    highest_score = max(scores.values())
    score_leaders = [player for player in game.players if scores[player.id] == highest_score]
    if len(score_leaders) == 1:
        return "highest score"
    highest_chip3 = max(player.chip3 for player in score_leaders)
    chip_leaders = [player for player in score_leaders if player.chip3 == highest_chip3]
    if len(chip_leaders) == 1:
        return "most 3-value chips among tied players"
    if game.last_actor_id == winner_id:
        return "last acting player among tied players"
    return "stable player order fallback"


def update_anti_monopoly(game: GameState) -> None:
    for company in COMPANIES:
        counts = {
            player.id: count_company(player.portfolio, company.id)
            for player in game.players
        }
        max_count = max(counts.values())
        if max_count <= 0:
            game.anti_monopoly[company.id] = None
            continue
        leaders = [player_id for player_id, count in counts.items() if count == max_count]
        current_holder = game.anti_monopoly.get(company.id)
        if len(leaders) == 1:
            game.anti_monopoly[company.id] = leaders[0]
        elif current_holder not in leaders:
            game.anti_monopoly[company.id] = None


def public_view(game: GameState, viewer_id: str | None = None) -> GameView:
    current_player = game.players[game.current_player_index]
    players = [
        PublicPlayer(
            id=player.id,
            name=player.name,
            hand_count=len(player.hand),
            hand=player.hand if player.id == viewer_id else None,
            portfolio=player.portfolio,
            portfolio_counts=dict(Counter(card.company_id for card in player.portfolio)),
            chip1=player.chip1,
            chip3=player.chip3,
            points=player.points,
            score=player_score(player),
        )
        for player in game.players
    ]
    return GameView(
        id=game.id,
        seed=game.seed,
        companies=COMPANIES,
        deck_count=len(game.deck),
        removed_count=len(game.removed_cards),
        market=game.market,
        players=players,
        current_player_id=current_player.id,
        current_player_index=game.current_player_index,
        phase=game.phase,
        anti_monopoly=game.anti_monopoly,
        legal_actions=legal_actions(game, viewer_id),
        last_actor_id=game.last_actor_id,
        settlement=game.settlement,
        log=game.log[-30:],
    )


def legal_actions(game: GameState, viewer_id: str | None) -> dict[str, object]:
    if game.phase == Phase.FINISHED or viewer_id != game.players[game.current_player_index].id:
        return {"can_act": False}
    player = game.players[game.current_player_index]
    if game.phase == Phase.TAKE:
        payable_count = sum(
            1
            for entry in game.market
            if game.anti_monopoly.get(entry.card.company_id) != player.id
        )
        return {
            "can_act": True,
            "can_draw_deck": bool(game.deck) and player.chip1 >= payable_count,
            "take_market_ids": [
                entry.id
                for entry in game.market
                if game.anti_monopoly.get(entry.card.company_id) != player.id
            ],
        }
    return {
        "can_act": True,
        "playable_card_ids": [card.id for card in player.hand],
        "market_blocked_company": game.turn_taken_from_market_company,
    }


def require_phase(game: GameState, phase: Phase) -> None:
    if game.phase != phase:
        raise GameError(f"Expected phase {phase}, got {game.phase}.")


def require_current_player(game: GameState, player_id: str) -> Player:
    player = game.players[game.current_player_index]
    if player.id != player_id:
        raise GameError("It is not this player's turn.")
    return player


def get_player(game: GameState, player_id: str | None) -> Player:
    for player in game.players:
        if player.id == player_id:
            return player
    raise GameError("Player not found.")


def count_company(cards: list[Card], company_id: str) -> int:
    return sum(1 for card in cards if card.company_id == company_id)


def player_score(player: Player) -> int:
    return player.chip1 + player.chip3 * 3 + player.points


def company_name(company_id: str) -> str:
    return COMPANY_BY_ID[company_id].name

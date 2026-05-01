import pytest

from startups.game import (
    COMPANIES,
    Card,
    GameError,
    MarketEntry,
    Phase,
    create_game,
    draw_deck,
    finish_game,
    play_card,
    public_view,
    take_market,
    update_anti_monopoly,
)


def test_setup_card_counts_are_correct():
    game = create_game(["A", "B", "C"], seed=1)

    assert sum(company.count for company in COMPANIES) == 45
    assert len(game.removed_cards) == 5
    assert [len(player.hand) for player in game.players] == [3, 3, 3]
    assert len(game.deck) == 45 - 5 - 9
    assert game.phase == Phase.TAKE


def test_public_view_hides_other_players_hands():
    game = create_game(["A", "B", "C"], seed=1)
    view = public_view(game, "p1")

    assert view.players[0].hand is not None
    assert view.players[1].hand is None
    assert view.players[2].hand is None


def test_draw_deck_pays_market_except_anti_monopoly_company():
    game = create_game(["A", "B", "C"], seed=1)
    player = game.players[0]
    player.portfolio.append(Card(id="octo-extra", company_id="octo"))
    update_anti_monopoly(game)
    game.market = [
        MarketEntry(id="m1", card=Card(id="octo-market", company_id="octo")),
        MarketEntry(id="m2", card=Card(id="moon-market", company_id="moon")),
    ]

    draw_deck(game, "p1")

    assert game.market[0].chips == 0
    assert game.market[1].chips == 1
    assert player.chip1 == 9
    assert len(player.hand) == 4
    assert game.phase == Phase.PLAY


def test_draw_deck_requires_enough_one_chips():
    game = create_game(["A", "B", "C"], seed=1)
    game.players[0].chip1 = 0
    game.market = [MarketEntry(id="m1", card=Card(id="moon-market", company_id="moon"))]

    with pytest.raises(GameError):
        draw_deck(game, "p1")


def test_take_market_gets_card_and_chips():
    game = create_game(["A", "B", "C"], seed=1)
    game.market = [MarketEntry(id="m1", card=Card(id="moon-market", company_id="moon"), chips=2)]

    take_market(game, "p1", "m1")

    assert game.market == []
    assert game.players[0].chip1 == 12
    assert game.players[0].hand[-1].id == "moon-market"
    assert game.phase == Phase.PLAY


def test_cannot_return_same_company_after_taking_from_market():
    game = create_game(["A", "B", "C"], seed=1)
    game.market = [MarketEntry(id="m1", card=Card(id="moon-market", company_id="moon"))]
    take_market(game, "p1", "m1")

    with pytest.raises(GameError):
        play_card(game, "p1", "moon-market", "market")


def test_anti_monopoly_moves_only_on_strict_lead():
    game = create_game(["A", "B", "C"], seed=1)
    game.players[0].portfolio = [Card(id="octo-1", company_id="octo")]
    update_anti_monopoly(game)
    assert game.anti_monopoly["octo"] == "p1"

    game.players[1].portfolio = [Card(id="octo-2", company_id="octo")]
    update_anti_monopoly(game)
    assert game.anti_monopoly["octo"] == "p1"

    game.players[1].portfolio.append(Card(id="octo-3", company_id="octo"))
    update_anti_monopoly(game)
    assert game.anti_monopoly["octo"] == "p2"


def test_finish_game_adds_hands_and_settles_unique_majority():
    game = create_game(["A", "B", "C"], seed=1)
    for player in game.players:
        player.hand = []
        player.portfolio = []
        player.chip1 = 10
        player.chip3 = 2
        player.points = 0

    game.players[0].portfolio = [
        Card(id="octo-1", company_id="octo"),
        Card(id="octo-2", company_id="octo"),
    ]
    game.players[1].portfolio = [Card(id="octo-3", company_id="octo")]
    game.players[2].hand = [Card(id="octo-4", company_id="octo")]
    game.last_actor_id = "p3"

    finish_game(game)

    assert len(game.players[2].hand) == 0
    assert game.players[0].chip3 == 4
    assert game.players[1].chip3 == 1
    assert game.players[2].chip3 == 1
    assert game.settlement is not None
    octo = next(item for item in game.settlement.companies if item.company_id == "octo")
    assert octo.majority_player_id == "p1"
    assert octo.payments == {"p2": 1, "p3": 1}


def test_tied_majority_receives_no_payment():
    game = create_game(["A", "B", "C"], seed=1)
    for player in game.players:
        player.hand = []
        player.portfolio = []
        player.chip3 = 2

    game.players[0].portfolio = [Card(id="octo-1", company_id="octo")]
    game.players[1].portfolio = [Card(id="octo-2", company_id="octo")]
    game.players[2].portfolio = [Card(id="octo-3", company_id="octo")]

    finish_game(game)

    assert [player.chip3 for player in game.players] == [2, 2, 2]
    octo = next(item for item in game.settlement.companies if item.company_id == "octo")
    assert octo.majority_player_id is None
    assert octo.tied is True


def test_short_payment_uses_point_markers():
    game = create_game(["A", "B", "C"], seed=1)
    for player in game.players:
        player.hand = []
        player.portfolio = []
        player.chip1 = 0
        player.chip3 = 0

    game.players[0].portfolio = [Card(id="octo-1", company_id="octo"), Card(id="octo-2", company_id="octo")]
    game.players[1].portfolio = [Card(id="octo-3", company_id="octo")]

    finish_game(game)

    assert game.players[0].points == 3
    assert game.players[1].points == -3


def test_winner_tiebreak_uses_three_chips_then_last_actor():
    game = create_game(["A", "B", "C"], seed=1)
    for player in game.players:
        player.hand = []
        player.portfolio = []
        player.chip1 = 0
        player.chip3 = 0
        player.points = 0

    game.players[0].chip1 = 3
    game.players[1].chip3 = 1
    game.players[2].chip1 = 2
    finish_game(game)

    assert game.settlement.winner_id == "p2"
    assert game.settlement.tiebreak == "most 3-value chips among tied players"

    game = create_game(["A", "B", "C"], seed=1)
    for player in game.players:
        player.hand = []
        player.portfolio = []
        player.chip1 = 3
        player.chip3 = 0
    game.last_actor_id = "p3"
    finish_game(game)

    assert game.settlement.winner_id == "p3"
    assert game.settlement.tiebreak == "last acting player among tied players"

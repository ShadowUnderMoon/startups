from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .game import (
    GameError,
    GameView,
    create_game,
    draw_deck,
    new_store,
    play_card,
    public_view,
    restart_game,
    take_market,
)


class CreateGameRequest(BaseModel):
    player_names: list[str] = Field(min_length=3, max_length=7)
    seed: int | None = None


class PlayerActionRequest(BaseModel):
    player_id: str


class TakeMarketRequest(PlayerActionRequest):
    market_entry_id: str


class PlayCardRequest(PlayerActionRequest):
    card_id: str
    destination: Literal["portfolio", "market"]


app = FastAPI(title="Startups Game API")
store = new_store()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/games", response_model=GameView)
def create_game_endpoint(request: CreateGameRequest) -> GameView:
    try:
        game = store.add(create_game(request.player_names, request.seed))
        return public_view(game, game.players[0].id)
    except GameError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/games/{game_id}/state", response_model=GameView)
def get_state(game_id: str, viewer: str | None = Query(default=None)) -> GameView:
    try:
        return public_view(store.get(game_id), viewer)
    except GameError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/games/{game_id}/actions/draw-deck", response_model=GameView)
def draw_deck_endpoint(game_id: str, request: PlayerActionRequest) -> GameView:
    try:
        game = draw_deck(store.get(game_id), request.player_id)
        return public_view(game, request.player_id)
    except GameError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/games/{game_id}/actions/take-market", response_model=GameView)
def take_market_endpoint(game_id: str, request: TakeMarketRequest) -> GameView:
    try:
        game = take_market(store.get(game_id), request.player_id, request.market_entry_id)
        return public_view(game, request.player_id)
    except GameError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/games/{game_id}/actions/play-card", response_model=GameView)
def play_card_endpoint(game_id: str, request: PlayCardRequest) -> GameView:
    try:
        game = play_card(store.get(game_id), request.player_id, request.card_id, request.destination)
        viewer = game.players[game.current_player_index].id
        return public_view(game, viewer)
    except GameError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/games/{game_id}/restart", response_model=GameView)
def restart_endpoint(game_id: str) -> GameView:
    try:
        old_game = store.get(game_id)
        new_game = restart_game(old_game)
        new_game.id = game_id
        store.games[game_id] = new_game
        return public_view(new_game, new_game.players[0].id)
    except GameError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

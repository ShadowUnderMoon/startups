import type { GameView } from "./types";

const jsonHeaders = { "Content-Type": "application/json" };

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const message = payload?.detail ?? "Request failed";
    throw new Error(message);
  }
  return payload as T;
}

export function createGame(playerNames: string[], seed?: number): Promise<GameView> {
  return request<GameView>("/api/games", {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ player_names: playerNames, seed })
  });
}

export function fetchState(gameId: string, viewerId: string): Promise<GameView> {
  return request<GameView>(`/api/games/${gameId}/state?viewer=${encodeURIComponent(viewerId)}`);
}

export function drawDeck(gameId: string, playerId: string): Promise<GameView> {
  return request<GameView>(`/api/games/${gameId}/actions/draw-deck`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ player_id: playerId })
  });
}

export function takeMarket(gameId: string, playerId: string, marketEntryId: string): Promise<GameView> {
  return request<GameView>(`/api/games/${gameId}/actions/take-market`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ player_id: playerId, market_entry_id: marketEntryId })
  });
}

export function playCard(
  gameId: string,
  playerId: string,
  cardId: string,
  destination: "portfolio" | "market"
): Promise<GameView> {
  return request<GameView>(`/api/games/${gameId}/actions/play-card`, {
    method: "POST",
    headers: jsonHeaders,
    body: JSON.stringify({ player_id: playerId, card_id: cardId, destination })
  });
}

export function restartGame(gameId: string): Promise<GameView> {
  return request<GameView>(`/api/games/${gameId}/restart`, { method: "POST" });
}

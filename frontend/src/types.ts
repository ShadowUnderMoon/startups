export type Phase = "take" | "play" | "finished";

export type Company = {
  id: string;
  name: string;
  short_name: string;
  color: string;
  count: number;
};

export type Card = {
  id: string;
  company_id: string;
};

export type MarketEntry = {
  id: string;
  card: Card;
  chips: number;
};

export type PublicPlayer = {
  id: string;
  name: string;
  hand_count: number;
  hand: Card[] | null;
  portfolio: Card[];
  portfolio_counts: Record<string, number>;
  chip1: number;
  chip3: number;
  points: number;
  score: number;
};

export type SettlementCompany = {
  company_id: string;
  majority_player_id: string | null;
  tied: boolean;
  share_counts: Record<string, number>;
  payments: Record<string, number>;
};

export type Settlement = {
  companies: SettlementCompany[];
  scores: Record<string, number>;
  winner_id: string;
  tiebreak: string;
};

export type LegalActions = {
  can_act?: boolean;
  can_draw_deck?: boolean;
  take_market_ids?: string[];
  playable_card_ids?: string[];
  market_blocked_company?: string | null;
};

export type GameView = {
  id: string;
  seed: number | null;
  companies: Company[];
  deck_count: number;
  removed_count: number;
  market: MarketEntry[];
  players: PublicPlayer[];
  current_player_id: string;
  current_player_index: number;
  phase: Phase;
  anti_monopoly: Record<string, string | null>;
  legal_actions: LegalActions;
  last_actor_id: string | null;
  settlement: Settlement | null;
  log: string[];
};

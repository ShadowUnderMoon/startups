import { Eye, Play, Plus, RefreshCcw, Send, Shield, Wallet, X } from "lucide-react";
import { useMemo, useState } from "react";
import * as api from "./api";
import type { Card, Company, GameView, MarketEntry, PublicPlayer } from "./types";

const DEFAULT_NAMES = ["Alice", "Bob", "Chen"];

export function App() {
  const [namesText, setNamesText] = useState(DEFAULT_NAMES.join("\n"));
  const [seedText, setSeedText] = useState("");
  const [game, setGame] = useState<GameView | null>(null);
  const [viewerId, setViewerId] = useState<string | null>(null);
  const [locked, setLocked] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const currentPlayer = useMemo(
    () => game?.players.find((player) => player.id === game.current_player_id) ?? null,
    [game]
  );
  const viewer = useMemo(
    () => game?.players.find((player) => player.id === viewerId) ?? null,
    [game, viewerId]
  );

  async function run(action: () => Promise<GameView>, options?: { lockAfter?: boolean }) {
    if (!game && !options) return;
    setBusy(true);
    setError(null);
    try {
      const next = await action();
      setGame(next);
      setViewerId(next.current_player_id);
      setLocked(Boolean(options?.lockAfter && next.phase !== "finished"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreate() {
    const names = namesText
      .split("\n")
      .map((name) => name.trim())
      .filter(Boolean);
    const seed = seedText.trim() ? Number(seedText) : undefined;
    setBusy(true);
    setError(null);
    try {
      const next = await api.createGame(names, seed);
      setGame(next);
      setViewerId(next.current_player_id);
      setLocked(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error");
    } finally {
      setBusy(false);
    }
  }

  if (!game || !viewerId || !viewer || !currentPlayer) {
    return (
      <main className="shell setup-shell">
        <section className="setup-panel">
          <div>
            <p className="eyebrow">Startups Practice</p>
            <h1>本机轮流对局</h1>
          </div>
          <label>
            玩家名
            <textarea value={namesText} onChange={(event) => setNamesText(event.target.value)} rows={7} />
          </label>
          <label>
            随机种子
            <input value={seedText} onChange={(event) => setSeedText(event.target.value)} placeholder="可留空" />
          </label>
          {error && <div className="error">{error}</div>}
          <button className="primary-button" onClick={handleCreate} disabled={busy}>
            <Play size={18} />
            创建游戏
          </button>
        </section>
      </main>
    );
  }

  const companiesById = Object.fromEntries(game.companies.map((company) => [company.id, company]));
  const canAct = game.legal_actions.can_act && !locked && !busy;

  return (
    <main className="shell">
      {locked && (
        <div className="handoff">
          <div className="handoff-panel">
            <p className="eyebrow">下一位玩家</p>
            <h2>{currentPlayer.name}</h2>
            <button className="primary-button" onClick={() => setLocked(false)}>
              <Eye size={18} />
              查看手牌
            </button>
          </div>
        </div>
      )}

      <header className="topbar">
        <div>
          <p className="eyebrow">当前玩家</p>
          <h1>{currentPlayer.name}</h1>
        </div>
        <div className="top-stats">
          <Stat label="牌堆" value={game.deck_count} />
          <Stat label="移除" value={game.removed_count} />
          <Stat label="阶段" value={phaseLabel(game.phase)} />
        </div>
        <button
          className="ghost-button"
          onClick={() => run(() => api.restartGame(game.id))}
          disabled={busy}
          title="重新开始"
        >
          <RefreshCcw size={18} />
        </button>
      </header>

      {error && (
        <div className="error">
          <X size={16} />
          {error}
        </div>
      )}

      {game.phase === "finished" && <SettlementView game={game} companiesById={companiesById} />}

      <section className="board-layout">
        <aside className="players-panel">
          {game.players.map((player) => (
            <PlayerSummary
              key={player.id}
              player={player}
              active={player.id === game.current_player_id}
              companiesById={companiesById}
            />
          ))}
        </aside>

        <section className="table-panel">
          <CompanyStrip game={game} companiesById={companiesById} />
          <div className="section-heading">
            <h2>市场</h2>
            {game.phase === "take" && <span>选择市场牌，或从牌堆抽牌</span>}
          </div>
          <div className="market-grid">
            {game.market.length === 0 && <div className="empty-state">市场为空</div>}
            {game.market.map((entry) => (
              <MarketCard
                key={entry.id}
                entry={entry}
                company={companiesById[entry.card.company_id]}
                disabled={!canAct || game.phase !== "take" || !game.legal_actions.take_market_ids?.includes(entry.id)}
                onTake={() => run(() => api.takeMarket(game.id, currentPlayer.id, entry.id))}
              />
            ))}
          </div>
          <div className="deck-actions">
            <button
              className="primary-button"
              disabled={!canAct || game.phase !== "take" || !game.legal_actions.can_draw_deck}
              onClick={() => run(() => api.drawDeck(game.id, currentPlayer.id))}
            >
              <Plus size={18} />
              从牌堆拿牌
            </button>
          </div>
        </section>

        <section className="hand-panel">
          <div className="section-heading">
            <h2>{viewer.name} 的手牌</h2>
            <span>{viewer.hand_count} 张</span>
          </div>
          <div className="hand-grid">
            {(viewer.hand ?? []).map((card) => (
              <HandCard
                key={card.id}
                card={card}
                company={companiesById[card.company_id]}
                canPlay={Boolean(canAct && game.phase === "play")}
                marketBlocked={game.legal_actions.market_blocked_company === card.company_id}
                onPortfolio={() => run(() => api.playCard(game.id, viewer.id, card.id, "portfolio"), { lockAfter: true })}
                onMarket={() => run(() => api.playCard(game.id, viewer.id, card.id, "market"), { lockAfter: true })}
              />
            ))}
          </div>
        </section>
      </section>

      <section className="log-panel">
        <h2>日志</h2>
        <ol>
          {game.log.slice().reverse().map((line, index) => (
            <li key={`${line}-${index}`}>{line}</li>
          ))}
        </ol>
      </section>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function PlayerSummary({
  player,
  active,
  companiesById
}: {
  player: PublicPlayer;
  active: boolean;
  companiesById: Record<string, Company>;
}) {
  return (
    <div className={`player-summary ${active ? "active" : ""}`}>
      <div className="player-title">
        <strong>{player.name}</strong>
        <span>{player.hand_count} 手牌</span>
      </div>
      <div className="wallet-line">
        <Wallet size={16} />
        <span>1x {player.chip1}</span>
        <span>3x {player.chip3}</span>
        <span>分 {player.score}</span>
      </div>
      <div className="portfolio-row">
        {Object.entries(companiesById).map(([companyId, company]) => (
          <span key={companyId} style={{ borderColor: company.color }}>
            {company.short_name} {player.portfolio_counts[companyId] ?? 0}
          </span>
        ))}
      </div>
    </div>
  );
}

function CompanyStrip({
  game,
  companiesById
}: {
  game: GameView;
  companiesById: Record<string, Company>;
}) {
  const playersById = Object.fromEntries(game.players.map((player) => [player.id, player]));
  return (
    <div className="company-strip">
      {game.companies.map((company) => {
        const holderId = game.anti_monopoly[company.id];
        return (
          <div key={company.id} className="company-token" style={{ borderColor: company.color }}>
            <span>{companiesById[company.id].short_name}</span>
            <strong>{holderId ? playersById[holderId]?.name : "-"}</strong>
            <Shield size={15} />
          </div>
        );
      })}
    </div>
  );
}

function MarketCard({
  entry,
  company,
  disabled,
  onTake
}: {
  entry: MarketEntry;
  company: Company;
  disabled: boolean;
  onTake: () => void;
}) {
  return (
    <div className="share-card" style={{ borderTopColor: company.color }}>
      <div>
        <span className="card-code">{company.short_name}</span>
        <strong>{company.name}</strong>
      </div>
      <span className="chip-pill">+{entry.chips}</span>
      <button disabled={disabled} onClick={onTake}>
        <Send size={16} />
        拿取
      </button>
    </div>
  );
}

function HandCard({
  card,
  company,
  canPlay,
  marketBlocked,
  onPortfolio,
  onMarket
}: {
  card: Card;
  company: Company;
  canPlay: boolean;
  marketBlocked: boolean;
  onPortfolio: () => void;
  onMarket: () => void;
}) {
  return (
    <div className="share-card hand-card" style={{ borderTopColor: company.color }}>
      <div>
        <span className="card-code">{company.short_name}</span>
        <strong>{company.name}</strong>
      </div>
      <div className="card-actions">
        <button disabled={!canPlay} onClick={onPortfolio}>
          投资
        </button>
        <button disabled={!canPlay || marketBlocked} onClick={onMarket}>
          放市场
        </button>
      </div>
    </div>
  );
}

function SettlementView({
  game,
  companiesById
}: {
  game: GameView;
  companiesById: Record<string, Company>;
}) {
  if (!game.settlement) return null;
  const playersById = Object.fromEntries(game.players.map((player) => [player.id, player]));
  const winner = playersById[game.settlement.winner_id];
  return (
    <section className="settlement-panel">
      <div>
        <p className="eyebrow">胜者</p>
        <h2>{winner?.name}</h2>
        <span>{game.settlement.tiebreak}</span>
      </div>
      <div className="settlement-grid">
        {game.settlement.companies.map((item) => (
          <div key={item.company_id}>
            <strong>{companiesById[item.company_id].name}</strong>
            <span>
              {item.majority_player_id ? `${playersById[item.majority_player_id]?.name} 收款` : "最大股东平手"}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}

function phaseLabel(phase: string) {
  if (phase === "take") return "拿牌";
  if (phase === "play") return "出牌";
  return "结束";
}

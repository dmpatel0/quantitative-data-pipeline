from dataclasses import dataclass, field
from collections import defaultdict
from typing import List
from ..models import Order


@dataclass(slots=True)
class Asset:
    symbol: str
    last_price: float
    qty: float = field(default=0)


@dataclass(repr=False)
class Portfolio:
    capital: float
    assets: dict[str, Asset] = field(default_factory=dict)
    pending_orders: dict[str, List[Order]] = field(default_factory=lambda: defaultdict(list))
    initial_capital: float = field(init=False, compare=False)

    def __post_init__(self) -> None:
        self.initial_capital = self.capital

    @property
    def equity(self) -> float:
        return self.capital + sum(
            [asset.qty * asset.last_price for asset in self.assets.values()]
        )

    @property
    def pnl_pct(self) -> float:
        if not self.initial_capital:
            return 0.0
        return (self.equity - self.initial_capital) / self.initial_capital * 100

    def __repr__(self) -> str:
        holdings = [a for a in self.assets.values() if a.qty]
        lines = [
            "Portfolio",
            f"  Capital:  {self.capital:>14,.2f}",
            f"  Equity:   {self.equity:>14,.2f}",
            f"  P/L:      {self.pnl_pct:>+13.2f}%",
            "  Holdings:" + ("" if holdings else " none"),
        ]
        for a in sorted(holdings, key=lambda a: a.symbol):
            lines.append(
                f"    {a.symbol:<8} qty={a.qty:<10g} @ {a.last_price:>10,.2f}"
                f"  value={a.qty * a.last_price:>14,.2f}"
            )
        return "\n".join(lines)
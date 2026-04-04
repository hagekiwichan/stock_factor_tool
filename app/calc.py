from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple


class DCFError(ValueError):
    pass


@dataclass
class DCFInputs:
    company_name: str
    current_fcf: float
    growth_years: int = 10
    growth_rate: float = 0.03
    discount_rate: float = 0.08
    terminal_growth_rate: float = 0.01
    net_debt: float = 0.0
    shares_outstanding: float = 1.0
    margin_of_safety: float = 0.25
    current_price: float = 0.0
    notes: str = ""


@dataclass
class ValuationResult:
    enterprise_value: float
    equity_value: float
    intrinsic_value_per_share: float
    buy_below_price: float
    terminal_value: float
    pv_terminal_value: float
    projected_fcfs: List[float] = field(default_factory=list)
    pv_projected_fcfs: List[float] = field(default_factory=list)
    current_price: float = 0.0
    gap_pct: float = 0.0
    upside_pct: float = 0.0
    downside_pct: float = 0.0
    valuation_label: str = "現在株価未入力"
    safety_label: str = "現在株価未入力"


class DCFCalculator:
    @staticmethod
    def validate_inputs(inputs: DCFInputs) -> None:
        if not inputs.company_name.strip():
            raise DCFError("会社名を入力してください。")
        if inputs.current_fcf <= 0:
            raise DCFError("現在の年間FCFは 0 より大きくしてください。")
        if inputs.growth_years <= 0:
            raise DCFError("高成長を見込む年数は 1 以上にしてください。")
        if inputs.shares_outstanding <= 0:
            raise DCFError("発行済株式数は 0 より大きくしてください。")
        if inputs.discount_rate <= 0:
            raise DCFError("割引率は 0 より大きくしてください。")
        if inputs.discount_rate <= inputs.terminal_growth_rate:
            raise DCFError("割引率は永続成長率より大きくしてください。")
        if not (0 <= inputs.margin_of_safety < 1):
            raise DCFError("安全域は 0 以上 1 未満で入力してください。")
        if inputs.current_price < 0:
            raise DCFError("現在株価は 0 以上で入力してください。")

    @staticmethod
    def project_fcfs(current_fcf: float, growth_rate: float, years: int) -> List[float]:
        fcfs: List[float] = []
        fcf = current_fcf
        for _ in range(years):
            fcf *= 1 + growth_rate
            fcfs.append(fcf)
        return fcfs

    @staticmethod
    def discount_cashflows(cashflows: List[float], discount_rate: float) -> List[float]:
        return [cf / ((1 + discount_rate) ** (i + 1)) for i, cf in enumerate(cashflows)]

    @staticmethod
    def terminal_value(last_fcf: float, discount_rate: float, terminal_growth_rate: float) -> float:
        next_fcf = last_fcf * (1 + terminal_growth_rate)
        return next_fcf / (discount_rate - terminal_growth_rate)

    @classmethod
    def calculate(cls, inputs: DCFInputs) -> ValuationResult:
        cls.validate_inputs(inputs)

        fcfs = cls.project_fcfs(inputs.current_fcf, inputs.growth_rate, inputs.growth_years)
        pv_fcfs = cls.discount_cashflows(fcfs, inputs.discount_rate)
        tv = cls.terminal_value(fcfs[-1], inputs.discount_rate, inputs.terminal_growth_rate)
        pv_tv = tv / ((1 + inputs.discount_rate) ** inputs.growth_years)

        enterprise_value = sum(pv_fcfs) + pv_tv
        equity_value = enterprise_value - inputs.net_debt
        intrinsic_value_per_share = equity_value / inputs.shares_outstanding
        buy_below_price = intrinsic_value_per_share * (1 - inputs.margin_of_safety)

        gap_pct = 0.0
        upside_pct = 0.0
        downside_pct = 0.0
        valuation_label = "現在株価未入力"
        safety_label = "現在株価未入力"

        if inputs.current_price > 0:
            gap_pct = ((intrinsic_value_per_share / inputs.current_price) - 1) * 100
            if intrinsic_value_per_share >= inputs.current_price:
                upside_pct = gap_pct
                valuation_label = "割安"
            else:
                downside_pct = abs(gap_pct)
                valuation_label = "割高"

            safety_label = "安全域あり" if inputs.current_price <= buy_below_price else "安全域なし"

        return ValuationResult(
            enterprise_value=enterprise_value,
            equity_value=equity_value,
            intrinsic_value_per_share=intrinsic_value_per_share,
            buy_below_price=buy_below_price,
            terminal_value=tv,
            pv_terminal_value=pv_tv,
            projected_fcfs=fcfs,
            pv_projected_fcfs=pv_fcfs,
            current_price=inputs.current_price,
            gap_pct=gap_pct,
            upside_pct=upside_pct,
            downside_pct=downside_pct,
            valuation_label=valuation_label,
            safety_label=safety_label,
        )

    @classmethod
    def sensitivity_analysis(
        cls,
        base: DCFInputs,
        growth_rates: List[float],
        discount_rates: List[float],
    ) -> List[Tuple[float, float, float]]:
        results: List[Tuple[float, float, float]] = []
        for g in growth_rates:
            for r in discount_rates:
                if r <= 0 or r <= base.terminal_growth_rate:
                    continue
                case = DCFInputs(
                    company_name=base.company_name,
                    current_fcf=base.current_fcf,
                    growth_years=base.growth_years,
                    growth_rate=g,
                    discount_rate=r,
                    terminal_growth_rate=base.terminal_growth_rate,
                    net_debt=base.net_debt,
                    shares_outstanding=base.shares_outstanding,
                    margin_of_safety=base.margin_of_safety,
                    current_price=base.current_price,
                    notes=base.notes,
                )
                value = cls.calculate(case).intrinsic_value_per_share
                results.append((g, r, value))
        return results

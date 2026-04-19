"""Rebalancer adapter.

Wraps src/optimization/rebalancer.py for use in the FastAPI backend.
"""

from typing import Optional

import pandas as pd

from src.optimization.rebalancer import (
    build_rebalancing_plan,
    latest_availability_snapshot,
    RebalancingPlan,
)


class RebalancingResponse:
    """Response from rebalancing operation."""

    def __init__(self, plan: RebalancingPlan):
        self.plan = plan

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        return {
            "merged_snapshot": self.plan.merged_snapshot.to_dict(orient="records") if not self.plan.merged_snapshot.empty else [],
            "shortages": self.plan.shortages.to_dict(orient="records") if not self.plan.shortages.empty else [],
            "surpluses": self.plan.surpluses.to_dict(orient="records") if not self.plan.surpluses.empty else [],
            "transfers": self.plan.transfers.to_dict(orient="records") if not self.plan.transfers.empty else [],
        }

    def get_transfers(self) -> list[dict]:
        """Get just the transfer suggestions."""
        if self.plan.transfers.empty:
            return []
        return self.plan.transfers.to_dict(orient="records")


def get_rebalancing_suggestions(
    forecast_snapshot: pd.DataFrame,
    latest_availability: pd.DataFrame,
    shortage_buffer: float = 1.05,
    reserve_ratio: float = 0.85,
    max_distance_km: float = 22.0,
) -> RebalancingResponse:
    """Generate rebalancing suggestions.

    Args:
        forecast_snapshot: Predicted demand by zone
        latest_availability: Current vehicle availability
        shortage_buffer: Buffer factor for demand estimation
        reserve_ratio: Minimum reserve ratio for surpluses
        max_distance_km: Maximum transfer distance

    Returns:
        RebalancingResponse with transfer suggestions
    """
    plan = build_rebalancing_plan(
        forecast_snapshot=forecast_snapshot,
        latest_availability=latest_availability,
        shortage_buffer=shortage_buffer,
        reserve_ratio=reserve_ratio,
        max_distance_km=max_distance_km,
    )
    return RebalancingResponse(plan)


def get_current_availability(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Get the latest availability snapshot from data.

    Args:
        dataframe: Historical data with availability info

    Returns:
        DataFrame with current availability by zone
    """
    return latest_availability_snapshot(dataframe)


def get_zone_summary(
    plan: RebalancingPlan,
    zone: Optional[str] = None,
) -> dict:
    """Get a summary of rebalancing needs for a specific zone.

    Args:
        plan: Rebalancing plan
        zone: Optional zone to filter to

    Returns:
        Dictionary with zone summary
    """
    if zone:
        shortages = plan.shortages[plan.shortages["zone"] == zone]
        surpluses = plan.surpluses[plan.surpluses["zone"] == zone]
        transfers_in = plan.transfers[plan.transfers["to_zone"] == zone]
        transfers_out = plan.transfers[plan.transfers["from_zone"] == zone]
    else:
        shortages = plan.shortages
        surpluses = plan.surpluses
        transfers_in = plan.transfers
        transfers_out = plan.transfers

    return {
        "shortage_zones": len(shortages),
        "surplus_zones": len(surpluses),
        "total_shortage_units": int(shortages["shortage_units"].sum()) if not shortages.empty else 0,
        "total_surplus_units": int(surpluses["surplus_units"].sum()) if not surpluses.empty else 0,
        "transfer_suggestions": len(plan.transfers),
        "high_priority_transfers": len(plan.transfers[plan.transfers["priority"] == "High"]) if not plan.transfers.empty else 0,
    }
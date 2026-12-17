from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Tuple, Union

import requests

import utils
from client.api import ApiClient


@dataclass(frozen=True)
class Snapshot:
    block_height: int
    time_since_last_block_text: str
    block_details: dict
    difficulty_information: dict
    mining_data: dict
    tx_count_in_mempool: Union[int, str]
    total_fees_in_mempool: Union[int, float, str]
    halving_progress: float
    blocks_until_halving: int
    total_fees_btc: float
    total_fees_usd: float
    btc_price_usd: float
    block_finder_name: str

    def details(self) -> List[Tuple[str, str]]:
        return [
            ("Difficulty",      f"Difficulty: {self.block_details.get('difficulty', 0) / 1e12:.2f} T"),
            ("Halving",         f"Halving: {self.halving_progress:.2f}% ({self.blocks_until_halving})"),
            ("Next Adjustment", f"Next Adj.: {self.difficulty_information.get('progressPercent', 0):.2f}% ({self.difficulty_information.get('remainingBlocks', 0)})"),
            ("Txs Last Block",  f"Tx's: {self.block_details.get('tx_count', 'N/A')}"),
            ("Mempool Txs",     f"Tx's(MP): {self.tx_count_in_mempool}"),
            ("Fees Last Block", f"Fees: {self.total_fees_btc:.4f} BTC (${self.total_fees_usd:.2f})"),
            ("Mempool Fees",    f"Total Fees(MP): {float(self.total_fees_in_mempool) / 1e8:.4f} BTC (${float(self.total_fees_in_mempool) / 1e8 * self.btc_price_usd:.2f})" if self.total_fees_in_mempool not in ("N/A", None) else "Total Fees(MP): N/A"),
            ("Hashrate",        f"Hashrate: {self.mining_data.get('currentHashrate', 0) / 1e18:.2f} EH/s"),
        ]

    def visible_detail_texts(self, enabled_names: List[str]) -> List[str]:
        return [text for name, text in self.details() if name in enabled_names]

    def detail_cards(self, enabled_names: List[str]) -> List[Tuple[str, str]]:
        """Return display-ready values without repeating the card title."""
        values = {
            "Difficulty": f"{self.block_details.get('difficulty', 0) / 1e12:.2f} T",
            "Halving": f"{self.halving_progress:.2f}% ({self.blocks_until_halving})",
            "Next Adjustment": f"{self.difficulty_information.get('progressPercent', 0):.2f}% ({self.difficulty_information.get('remainingBlocks', 0)})",
            "Txs Last Block": f"{self.block_details.get('tx_count', 'N/A'):,}" if isinstance(self.block_details.get('tx_count'), int) else str(self.block_details.get('tx_count', 'N/A')),
            "Mempool Txs": f"{self.tx_count_in_mempool:,}" if isinstance(self.tx_count_in_mempool, int) else str(self.tx_count_in_mempool),
            "Fees Last Block": f"{self.total_fees_btc:.4f} BTC (${self.total_fees_usd:.2f})",
            "Mempool Fees": f"{float(self.total_fees_in_mempool) / 1e8:.4f} BTC (${float(self.total_fees_in_mempool) / 1e8 * self.btc_price_usd:.2f})" if self.total_fees_in_mempool not in ("N/A", None) else "N/A",
            "Hashrate": f"{self.mining_data.get('currentHashrate', 0) / 1e18:.2f} EH/s",
        }
        return [(name, values[name]) for name in enabled_names if name in values]


def get_time_since_last_block(block_details: dict) -> str:
    timestamp = block_details.get("timestamp")

    if timestamp is None:
        return "N/A"

    elapsed_seconds = int(time.time() - timestamp)

    if elapsed_seconds < 60:
        return f"{elapsed_seconds} sec ago"

    return f"{elapsed_seconds // 60} min ago"


class DataUpdater:
    def __init__(self, api: ApiClient):
        self.api = api
        self.block_hash = None
        self.priced_at = self.mined_at = float("-inf")

    def _load_block(self, height, block_hash):
        details = self.api.block_details(block_hash)
        if details["height"] != height or details["id"] != block_hash:
            raise ValueError("Inconsistent block data")
        try:
            block = self.api.mempool(f"/v1/block/{block_hash}")
            extras = block.get("extras") or {}
        except (requests.RequestException, ValueError):
            extras = {}
        finder = (extras.get("pool") or {}).get("name") or "Unknown"
        fees = extras.get("totalFees")
        if fees is None:
            coinbase = self.api.mempool(f"/block/{block_hash}/txs")[0]
            reward = sum(output["value"] for output in coinbase["vout"])
            fees = reward - round(utils.calculate_block_subsidy(height) * 1e8)
        adjustment = self.api.mempool("/v1/difficulty-adjustment")
        # Validate before replacing the single cached block.
        details = {
            "difficulty": float(details["difficulty"]),
            "timestamp": int(details["timestamp"]),
            "tx_count": int(details["tx_count"]),
        }
        adjustment = {
            "progressPercent": float(adjustment["progressPercent"]),
            "remainingBlocks": int(adjustment["remainingBlocks"]),
        }
        self.fees = fees / 1e8
        self.adjustment = adjustment
        self.finder = str(finder)[:128]
        self.details = details
        self.block_hash = block_hash

    def fetch(self) -> Snapshot:
        block_height = self.api.mempool("/blocks/tip/height")
        if type(block_height) is not int or block_height <= 0:
            raise ValueError("Invalid height")
        block_hash = self.api.block_hash(block_height)
        if self.block_hash != block_hash:
            self._load_block(block_height, block_hash)
        halving_progress, blocks_until_halving = utils.get_halving_progress(block_height)

        now = time.monotonic()
        if now - self.mined_at >= 600:
            mining = self.api.mempool("/v1/mining/hashrate/1m")
            self.hashrate = float(mining["currentHashrate"])
            self.mined_at = now
        if now - self.priced_at >= 60:
            self.price = float(self.api.mempool("/v1/prices")["USD"])
            self.priced_at = now
        mempool = self.api.mempool("/mempool")

        return Snapshot(
            block_height=block_height,
            time_since_last_block_text=get_time_since_last_block(self.details),
            block_details=self.details,
            difficulty_information=self.adjustment,
            mining_data={"currentHashrate": self.hashrate},
            tx_count_in_mempool=int(mempool["count"]),
            total_fees_in_mempool=int(mempool["total_fee"]),
            halving_progress=halving_progress,
            blocks_until_halving=blocks_until_halving,
            total_fees_btc=self.fees,
            total_fees_usd=self.price * self.fees,
            btc_price_usd=self.price,
            block_finder_name=self.finder,
        )

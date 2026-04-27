from dataclasses import dataclass
from typing import Optional

@dataclass
class FuelRecord:
    id: str
    vehicle_id: str
    user_id: str
    date: str
    odometer: float
    fuel_amount: float
    price_per_unit: float
    total_cost: float
    is_full_tank: bool
    station_name: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class FuelRecordCreate:
    date: str
    odometer: float
    fuel_amount: float
    price_per_unit: float
    total_cost: float
    is_full_tank: bool
    station_name: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            'date': self.date,
            'odometer': self.odometer,
            'fuel_amount': self.fuel_amount,
            'price_per_unit': self.price_per_unit,
            'total_cost': self.total_cost,
            'is_full_tank': self.is_full_tank,
            'station_name': self.station_name,
            'notes': self.notes
        }


@dataclass
class FuelRecordPage:
    content: list
    page: int
    size: int
    total_pages: int
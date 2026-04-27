from dataclasses import dataclass
from typing import Optional


@dataclass
class Vehicle:
    id: str
    owner_id: str
    brand: str
    model: str
    year: int
    license_plate: str
    fuel_type: str
    tank_capacity: float
    initial_odometer: float
    is_active: bool


@dataclass
class VehicleCreate:
    brand: str
    model: str
    year: int
    license_plate: str
    fuel_type: str          # PETROL | DIESEL | GAS | ELECTRIC | HYBRID
    tank_capacity: float
    initial_odometer: float

    def to_dict(self) -> dict:
        return {
            'brand': self.brand,
            'model': self.model,
            'year': self.year,
            'license_plate': self.license_plate,
            'fuel_type': self.fuel_type,
            'tank_capacity': self.tank_capacity,
            'initial_odometer': self.initial_odometer
        }


@dataclass
class VehiclePage:
    content: list
    page: int
    size: int
    total_pages: int
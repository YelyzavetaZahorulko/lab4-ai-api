from src.api.vehicle_api import VehicleApi
from src.api.fuel_record_api import FuelRecordApi


class FuelTrackerClient:

    def __init__(self, base_url: str, timeout: int = 5, retry_count: int = 3):
        self.base_url = base_url
        self.timeout = timeout
        self.retry_count = retry_count

        self.vehicles = VehicleApi(base_url, timeout, retry_count)
        self.fuel_records = FuelRecordApi(base_url, timeout, retry_count)
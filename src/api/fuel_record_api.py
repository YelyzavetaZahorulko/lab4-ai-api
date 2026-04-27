from src.api.base_api import BaseApi
from src.models.fuel_record import FuelRecord, FuelRecordCreate, FuelRecordPage
from typing import Optional


class FuelRecordApi(BaseApi):

    def get_all(self, vehicle_id: str, page: int = 0, size: int = 20,
                is_full_tank: bool = None,
                date_from: str = None,
                date_to: str = None) -> FuelRecordPage:
        params = {'page': page, 'size': size}
        if is_full_tank is not None:
            params['is_full_tank'] = is_full_tank
        if date_from:
            params['date_from'] = date_from
        if date_to:
            params['date_to'] = date_to

        response = self._request(
            'GET',
            f'/vehicles/{vehicle_id}/fuel-records',
            params=params
        )

        if response.status_code == 400:
            raise ValueError(response.json().get('message'))

        if response.status_code == 404:
            raise ValueError(f"Автомобіль {vehicle_id} не знайдено")

        data = response.json()
        records = [FuelRecord(**item) for item in data['content']]

        return FuelRecordPage(
            content=records,
            page=data['page'],
            size=data['size'],
            total_pages=data['total_pages']
        )

    def get_by_id(self, vehicle_id: str, record_id: str) -> Optional[FuelRecord]:
        response = self._request(
            'GET',
            f'/vehicles/{vehicle_id}/fuel-records/{record_id}'
        )

        if response.status_code == 404:
            return None

        return FuelRecord(**response.json())

    def create(self, vehicle_id: str, data: FuelRecordCreate) -> FuelRecord:
        response = self._request(
            'POST',
            f'/vehicles/{vehicle_id}/fuel-records',
            json=data.to_dict()
        )

        if response.status_code == 404:
            raise ValueError(f"Автомобіль {vehicle_id} не знайдено")

        if response.status_code == 422:
            raise ValueError(response.json().get('message'))

        return FuelRecord(**response.json())

    def update(self, vehicle_id: str, record_id: str,
               data: FuelRecordCreate) -> Optional[FuelRecord]:
        response = self._request(
            'PUT',
            f'/vehicles/{vehicle_id}/fuel-records/{record_id}',
            json=data.to_dict()
        )

        if response.status_code == 404:
            return None

        if response.status_code == 422:
            raise ValueError(response.json().get('message'))

        return FuelRecord(**response.json())

    def delete(self, vehicle_id: str, record_id: str) -> bool:
        response = self._request(
            'DELETE',
            f'/vehicles/{vehicle_id}/fuel-records/{record_id}'
        )

        if response.status_code == 404:
            return False

        return True
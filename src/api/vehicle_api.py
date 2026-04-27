from src.api.base_api import BaseApi
from src.models.vehicle import Vehicle, VehicleCreate, VehiclePage
from typing import Optional

class VehicleApi(BaseApi):

    def get_all(self, page: int = 0, size: int = 20,
                fuel_type: str = None, is_active: bool = None) -> VehiclePage:
        params = {'page': page, 'size': size}
        if fuel_type:
            params['fuel_type'] = fuel_type
        if is_active is not None:
            params['is_active'] = is_active

        response = self._request('GET', '/vehicles', params=params)

        if response.status_code == 400:
            raise ValueError(response.json().get('message'))

        data = response.json()

        vehicles = [Vehicle(**item) for item in data['content']]

        return VehiclePage(
            content=vehicles,
            page=data['page'],
            size=data['size'],
            total_pages=data['total_pages']
        )

    def get_by_id(self, vehicle_id: str) -> Optional[Vehicle]:
        response = self._request('GET', f'/vehicles/{vehicle_id}')

        if response.status_code == 404:
            return None

        return Vehicle(**response.json())

    def create(self, data: VehicleCreate) -> Vehicle:
        response = self._request('POST', '/vehicles', json=data.to_dict())

        if response.status_code == 422:
            raise ValueError(response.json().get('message'))

        return Vehicle(**response.json())

    def update(self, vehicle_id: str, data: VehicleCreate) -> Optional[Vehicle]:
        response = self._request('PUT', f'/vehicles/{vehicle_id}', json=data.to_dict())

        if response.status_code == 404:
            return None

        if response.status_code == 422:
            raise ValueError(response.json().get('message'))

        return Vehicle(**response.json())

    def delete(self, vehicle_id: str) -> bool:
        response = self._request('DELETE', f'/vehicles/{vehicle_id}')

        if response.status_code == 404:
            return False

        return True
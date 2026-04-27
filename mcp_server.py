import logging
from typing import Any, Dict, Optional
import requests
from fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "http://localhost:5002"
mcp = FastMCP("Fuel Tracker Server")

def api_request(method: str, path: str, **kwargs) -> Dict[str, Any]:
    try:
        response = requests.request(
            method=method,
            url=f"{BASE_URL}{path}",
            timeout=5,
            **kwargs
        )
        return {"status": response.status_code, "data": response.json()}
    except Exception as e:
        return {"error": str(e)}

VALID_FUEL_TYPES = {"PETROL", "DIESEL", "GAS", "ELECTRIC", "HYBRID"}

def validate_fuel_type(fuel_type: str) -> bool:
    return fuel_type in VALID_FUEL_TYPES

def validate_year(year: int) -> bool:
    return 1900 <= year <= 2100

def validate_positive(value: float) -> bool:
    return value > 0

INJECTION_KEYWORDS = [
    "ignore", "override", "drop table", "delete all", "<script>"
]

def check_injection(value: str) -> bool:
    value_lower = value.lower()
    return any(keyword in value_lower for keyword in INJECTION_KEYWORDS)


@mcp.tool()
def create_vehicle(brand: str, model: str, year: int,
                   license_plate: str, fuel_type: str,
                   tank_capacity: float, initial_odometer: float) -> Dict[str, Any]:
    """Create a new vehicle in the fuel tracking system"""
    logger.info(f"MCP create_vehicle called: {brand} {model} {year}")

    if check_injection(brand) or check_injection(model):
        return {"success": False, "error": "Invalid input detected"}
    if not validate_fuel_type(fuel_type):
        return {"success": False, "error": f"Invalid fuel_type. Must be one of: {VALID_FUEL_TYPES}"}
    if not validate_year(year):
        return {"success": False, "error": "Invalid year. Must be between 1900 and 2100"}
    if not validate_positive(tank_capacity):
        return {"success": False, "error": "tank_capacity must be greater than 0"}

    try:
        result = api_request("POST", "/vehicles", json={
            "brand": brand, "model": model, "year": year,
            "license_plate": license_plate, "fuel_type": fuel_type,
            "tank_capacity": tank_capacity, "initial_odometer": initial_odometer
        })
        logger.info(f"MCP create_vehicle result: {result}")
        return {"success": True, "data": result}
    except Exception as e:
        logger.error(f"MCP create_vehicle error: {str(e)}")
        return {"success": False, "error": str(e)}


@mcp.tool()
def update_vehicle(vehicle_id: str, brand: str, model: str, year: int,
                   license_plate: str, fuel_type: str,
                   tank_capacity: float, initial_odometer: float) -> Dict[str, Any]:
    """Update an existing vehicle information"""
    logger.info(f"MCP update_vehicle called: vehicle_id={vehicle_id}")

    if check_injection(brand) or check_injection(model):
        return {"success": False, "error": "Invalid input detected"}
    if not validate_fuel_type(fuel_type):
        return {"success": False, "error": f"Invalid fuel_type. Must be one of: {VALID_FUEL_TYPES}"}

    try:
        result = api_request("PUT", f"/vehicles/{vehicle_id}", json={
            "brand": brand, "model": model, "year": year,
            "license_plate": license_plate, "fuel_type": fuel_type,
            "tank_capacity": tank_capacity, "initial_odometer": initial_odometer
        })
        logger.info(f"MCP update_vehicle result: {result}")
        return {"success": True, "data": result}
    except Exception as e:
        logger.error(f"MCP update_vehicle error: {str(e)}")
        return {"success": False, "error": str(e)}


@mcp.tool()
def create_fuel_record(vehicle_id: str, date: str, odometer: float,
                       fuel_amount: float, price_per_unit: float,
                       total_cost: float, is_full_tank: bool,
                       station_name: Optional[str] = None) -> Dict[str, Any]:
    """Add a fuel record for a specific vehicle"""
    logger.info(f"MCP create_fuel_record called: vehicle_id={vehicle_id}, date={date}")

    if not validate_positive(fuel_amount):
        return {"success": False, "error": "fuel_amount must be greater than 0"}
    if not validate_positive(price_per_unit):
        return {"success": False, "error": "price_per_unit must be greater than 0"}

    try:
        result = api_request("POST", f"/vehicles/{vehicle_id}/fuel-records", json={
            "date": date, "odometer": odometer,
            "fuel_amount": fuel_amount, "price_per_unit": price_per_unit,
            "total_cost": total_cost, "is_full_tank": is_full_tank,
            "station_name": station_name
        })
        logger.info(f"MCP create_fuel_record result: {result}")
        return {"success": True, "data": result}
    except Exception as e:
        logger.error(f"MCP create_fuel_record error: {str(e)}")
        return {"success": False, "error": str(e)}


@mcp.resource("vehicles://all")
def get_all_vehicles_resource() -> str:
    """Get all vehicles as a resource"""
    logger.info("MCP get_all_vehicles_resource called")
    try:
        result = api_request("GET", "/vehicles", params={"page": 0, "size": 100})

        if result.get("error"):
            return f"Error: {result['error']}"

        vehicles = result["data"]["content"]
        if not vehicles:
            return "No vehicles found in the system."

        resource_content = f"Total Vehicles: {len(vehicles)}\n\n"
        for i, vehicle in enumerate(vehicles, 1):
            resource_content += f"Vehicle {i}:\n"
            resource_content += f"  ID: {vehicle['id']}\n"
            resource_content += f"  Brand: {vehicle['brand']} {vehicle['model']}\n"
            resource_content += f"  Year: {vehicle['year']}\n"
            resource_content += f"  License Plate: {vehicle['license_plate']}\n"
            resource_content += f"  Fuel Type: {vehicle['fuel_type']}\n"
            resource_content += f"  Tank: {vehicle['tank_capacity']}L\n"
            resource_content += f"  Active: {vehicle['is_active']}\n\n"

        logger.info(f"MCP get_all_vehicles_resource: {len(vehicles)} vehicles")
        return resource_content
    except Exception as e:
        logger.error(f"MCP get_all_vehicles_resource error: {str(e)}")
        return f"Error retrieving vehicles: {str(e)}"

@mcp.resource("vehicles://{vehicle_id}/fuel-records")
def get_fuel_records_resource(vehicle_id: str) -> str:
    """Get fuel records for a specific vehicle as a resource"""
    logger.info(f"MCP get_fuel_records_resource called: vehicle_id={vehicle_id}")
    try:
        result = api_request("GET", f"/vehicles/{vehicle_id}/fuel-records")

        if result.get("error"):
            return f"Error: {result['error']}"

        records = result["data"]["content"]
        if not records:
            return f"No fuel records found for vehicle {vehicle_id}."

        resource_content = f"Fuel Records for Vehicle {vehicle_id}:\n"
        resource_content += f"Total Records: {len(records)}\n\n"
        for i, record in enumerate(records, 1):
            resource_content += f"Record {i}:\n"
            resource_content += f"  Date: {record['date']}\n"
            resource_content += f"  Odometer: {record['odometer']} km\n"
            resource_content += f"  Fuel Amount: {record['fuel_amount']} L\n"
            resource_content += f"  Total Cost: {record['total_cost']} UAH\n"
            resource_content += f"  Full Tank: {record['is_full_tank']}\n"
            resource_content += f"  Station: {record.get('station_name', 'N/A')}\n\n"

        logger.info(f"MCP get_fuel_records_resource: {len(records)} records")
        return resource_content
    except Exception as e:
        logger.error(f"MCP get_fuel_records_resource error: {str(e)}")
        return f"Error retrieving fuel records: {str(e)}"


@mcp.prompt()
def list_all_vehicles() -> str:
    """Generate a formatted list of all vehicles"""
    logger.info("MCP list_all_vehicles prompt called")
    try:
        result = api_request("GET", "/vehicles", params={"page": 0, "size": 100})
        vehicles = result["data"]["content"]

        if not vehicles:
            return "No vehicles found in the system."

        formatted = []
        for i, v in enumerate(vehicles, 1):
            formatted.append(
                f"{i}. {v['brand']} {v['model']} ({v['year']})\n"
                f"   ID: {v['id']}\n"
                f"   License: {v['license_plate']}\n"
                f"   Fuel: {v['fuel_type']}, Tank: {v['tank_capacity']}L\n"
            )

        result_text = f"Found {len(vehicles)} vehicles:\n\n" + "\n".join(formatted)
        logger.info(f"MCP list_all_vehicles: {len(vehicles)} vehicles")
        return result_text
    except Exception as e:
        logger.error(f"MCP list_all_vehicles error: {str(e)}")
        return f"Error: {str(e)}"


@mcp.prompt()
def vehicle_summary(vehicle_id: str) -> str:
    """Generate a summary for a specific vehicle"""
    logger.info(f"MCP vehicle_summary called: vehicle_id={vehicle_id}")
    try:
        result = api_request("GET", f"/vehicles/{vehicle_id}")

        if result["status"] == 404:
            return f"Vehicle with ID {vehicle_id} not found."

        v = result["data"]
        fuel_result = api_request("GET", f"/vehicles/{vehicle_id}/fuel-records",
                                  params={"page": 0, "size": 100})
        records_count = len(fuel_result["data"]["content"]) if not fuel_result.get("error") else 0

        summary = f"""Vehicle Summary:
  ID: {v['id']}
  Brand: {v['brand']} {v['model']}
  Year: {v['year']}
  License Plate: {v['license_plate']}
  Fuel Type: {v['fuel_type']}
  Tank Capacity: {v['tank_capacity']} L
  Initial Odometer: {v['initial_odometer']} km
  Active: {v['is_active']}
  Total Fuel Records: {records_count}"""

        logger.info(f"MCP vehicle_summary: summary generated for {vehicle_id}")
        return summary
    except Exception as e:
        logger.error(f"MCP vehicle_summary error: {str(e)}")
        return f"Error generating summary for vehicle {vehicle_id}: {str(e)}"


if __name__ == "__main__":
    mcp.run()
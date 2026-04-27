import asyncio
import json
import os
import uuid

import httpx
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.types import Message, Part, Role, SendMessageRequest, StreamResponse


async def send_task(agent_url: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=30) as http_client:
        card = await A2ACardResolver(http_client, agent_url).get_agent_card()
        client = ClientFactory(
            ClientConfig(streaming=False, polling=False, httpx_client=http_client)
        ).create(card)
        request = SendMessageRequest(
            message=Message(
                message_id=uuid.uuid4().hex,
                role=Role.ROLE_USER,
                parts=[Part(text=json.dumps(payload, ensure_ascii=True))],
            )
        )
        resp_last: StreamResponse | None = None
        async for response in client.send_message(request):
            resp_last = response

    if resp_last is None or not resp_last.task:
        raise RuntimeError("A2A response is not a Task")

    artifacts = resp_last.task.artifacts or []
    if not artifacts:
        return {"ok": False, "error": "No artifacts in task"}
    return json.loads(artifacts[-1].parts[0].text)


async def main() -> None:
    consumer_url = os.getenv("CONSUMER_AGENT_URL", "http://localhost:10021")

    data1 = {
        "action": "ensure_vehicle_and_refuel",
        "data": {
            "license_plate": "AA1234BB",
            "brand": "Hyundai",
            "model": "Elantra",
            "year": 2017,
            "fuel_type": "PETROL",
            "tank_capacity": 40,
            "initial_odometer": 5000,
            "fuel_record": {
                "date": "2026-04-27",
                "odometer": 5500,
                "fuel_amount": 22.5,
                "price_per_unit": 55.2,
                "total_cost": 1242,
                "is_full_tank": False,
                "station_name": "OKKO",
            },
        },
    }
    print("Task 1 (integretion):")
    print(json.dumps(await send_task(consumer_url, data1), indent=2, ensure_ascii=True))

    print("\nTask 2 (list vehicels):")
    print(json.dumps(await send_task(consumer_url, {"action": "list_vehicles"}), indent=2, ensure_ascii=True))


if __name__ == "__main__":
    asyncio.run(main())

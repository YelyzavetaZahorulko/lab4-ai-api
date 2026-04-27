import json
import os
import uuid
from dataclasses import asdict
from typing import Any

import httpx
import uvicorn
from starlette.applications import Starlette
from a2a.client import A2ACardResolver, ClientConfig, ClientFactory
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Artifact,
    Message,
    Part,
    Role,
    SendMessageRequest,
    StreamResponse,
    Task,
    TaskArtifactUpdateEvent,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
)

from src.client import FuelTrackerClient
from src.models.fuel_record import FuelRecordCreate


class FuelConsumerExecutor(AgentExecutor):
    def __init__(self) -> None:
        super().__init__()
        self.client = FuelTrackerClient(base_url=os.getenv("FUEL_API_URL", "http://localhost:5002"))
        self.producer_url = os.getenv("PRODUCER_AGENT_URL", "http://localhost:10020")

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        if not context.message:
            raise ValueError("Missing message")

        task = context.current_task or Task(
            id=context.task_id,
            context_id=context.context_id,
            status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
        )
        if context.current_task is None:
            await event_queue.enqueue_event(task)

        try:
            payload = json.loads(context.get_user_input())
            action = payload.get("action")
            data = payload.get("data", {})
            result = await self._handle_action(action, data)
            text = json.dumps({"ok": True, "result": result}, ensure_ascii=True, default=str)
            state = TaskState.TASK_STATE_COMPLETED
        except Exception as exc:
            text = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=True)
            state = TaskState.TASK_STATE_FAILED

        await event_queue.enqueue_event(
            TaskArtifactUpdateEvent(
                append=False,
                context_id=task.context_id,
                task_id=task.id,
                last_chunk=True,
                artifact=Artifact(
                    artifact_id="consumer_result",
                    name="consumer_result",
                    description="Result of consumer operation",
                    parts=[Part(text=text)],
                ),
            )
        )
        await event_queue.enqueue_event(
            TaskStatusUpdateEvent(
                status=TaskStatus(state=state),
                context_id=task.context_id,
                task_id=task.id,
            )
        )

    async def _handle_action(self, action: str, data: dict[str, Any]) -> dict[str, Any]:
        if action == "list_vehicles":
            page = self.client.vehicles.get_all(page=0, size=100)
            return {"vehicles": [asdict(v) for v in page.content], "total": len(page.content)}

        if action == "ensure_vehicle_and_refuel":
            plate = data["license_plate"]
            vehicle = self._find_vehicle_by_plate(plate)
            made_by_prod = False
            if vehicle is None:
                producer_payload = {
                    "action": "create_vehicle",
                    "data": {
                        "brand": data["brand"],
                        "model": data["model"],
                        "year": data["year"],
                        "license_plate": plate,
                        "fuel_type": data["fuel_type"],
                        "tank_capacity": data["tank_capacity"],
                        "initial_odometer": data["initial_odometer"],
                    },
                }
                producer_result = await self._send_to_producer(producer_payload)
                vehicle = producer_result["result"]
                made_by_prod = True

            fuel_data = data["fuel_record"]
            record = self.client.fuel_records.create(
                vehicle["id"],
                FuelRecordCreate(
                    date=fuel_data["date"],
                    odometer=fuel_data["odometer"],
                    fuel_amount=fuel_data["fuel_amount"],
                    price_per_unit=fuel_data["price_per_unit"],
                    total_cost=fuel_data["total_cost"],
                    is_full_tank=fuel_data["is_full_tank"],
                    station_name=fuel_data.get("station_name"),
                    notes=fuel_data.get("notes"),
                ),
            )
            return {
                "vehicle_created_by_producer": made_by_prod,
                "vehicle": vehicle,
                "fuel_record": asdict(record),
            }

        raise ValueError(f"Unsupported action for consumer: {action}")

    def _find_vehicle_by_plate(self, license_plate: str) -> dict[str, Any] | None:
        page = self.client.vehicles.get_all(page=0, size=100)
        for vehicle in page.content:
            if vehicle.license_plate == license_plate:
                return asdict(vehicle)
        return None

    async def _send_to_producer(self, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=30) as http_client:
            card = await A2ACardResolver(http_client, self.producer_url).get_agent_card()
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
            raise RuntimeError("Producer did not return a task result")

        artifacts = resp_last.task.artifacts or []
        if not artifacts:
            raise RuntimeError("Producer did not return artifacts")
        artifact_text = artifacts[-1].parts[0].text
        decoded = json.loads(artifact_text)
        if not decoded.get("ok"):
            raise RuntimeError(decoded.get("error", "Producer operation failed"))
        return decoded

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise RuntimeError("Cancel is not supported")


def build_agent_card(host: str, port: int) -> AgentCard:
    base_url = os.getenv("CONSUMER_AGENT_URL", f"http://localhost:{port}")
    return AgentCard(
        name="Fuel Consumer Agent",
        description="Reads vehicels and coordnates producer for create ops.",
        supported_interfaces=[
            AgentInterface(
                url=f"{base_url}/",
                protocol_binding="JSONRPC",
            )
        ],
        version="1.0.0",
        default_input_modes=["text"],
        default_output_modes=["text"],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        skills=[
            AgentSkill(
                id="list_vehicles",
                name="List vehicels",
                description='Accepts JSON: {"action":"list_vehicles"}',
                tags=["fuel", "vehicle", "read"],
                examples=['{"action":"list_vehicles"}'],
            ),
            AgentSkill(
                id="ensure_vehicle_and_refuel",
                name="Enshure vehicle and refuel",
                description="Finds vehicel by plate, calls producer if missing, then adds fuel rec.",
                tags=["fuel", "integration", "multi-agent"],
                examples=['{"action":"ensure_vehicle_and_refuel","data":{"license_plate":"AA1234BB","brand":"Hyundai","model":"Elantra","year":2017,"fuel_type":"PETROL","tank_capacity":40,"initial_odometer":5000,"fuel_record":{"date":"2026-04-27","odometer":5500,"fuel_amount":20,"price_per_unit":56.2,"total_cost":1124,"is_full_tank":false}}}'],
            ),
        ],
    )


def main() -> None:
    host = os.getenv("CONSUMER_HOST", "0.0.0.0")
    port = int(os.getenv("CONSUMER_PORT", "10021"))
    agent_card = build_agent_card(host, port)

    handler = DefaultRequestHandler(
        agent_executor=FuelConsumerExecutor(),
        task_store=InMemoryTaskStore(),
        agent_card=agent_card,
    )
    app = Starlette(
        routes=[
            *create_jsonrpc_routes(handler, rpc_url="/"),
            *create_agent_card_routes(agent_card),
        ]
    )
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()

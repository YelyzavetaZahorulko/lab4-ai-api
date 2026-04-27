import json
import os
from dataclasses import asdict
from typing import Any

import uvicorn
from starlette.applications import Starlette
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    Artifact,
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentSkill,
    Part,
    Task,
    TaskArtifactUpdateEvent,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
)


from src.client import FuelTrackerClient
from src.models.fuel_record import FuelRecordCreate
from src.models.vehicle import VehicleCreate


class FuelProducerExecutor(AgentExecutor):
    def __init__(self) -> None:
        super().__init__()
        self.client = FuelTrackerClient(base_url=os.getenv("FUEL_API_URL", "http://localhost:5002"))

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
            result = self._handle_action(action, data)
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
                    artifact_id="producer_result",
                    name="producer_result",
                    description="Result of producer operation",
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

    def _handle_action(self, action: str, data: dict[str, Any]) -> dict[str, Any]:
        if action == "create_vehicle":
            vehicle = self.client.vehicles.create(VehicleCreate(**data))
            return asdict(vehicle)
        if action == "create_fuel_record":
            vehicle_id = data["vehicle_id"]
            record_data = {k: v for k, v in data.items() if k != "vehicle_id"}
            record = self.client.fuel_records.create(vehicle_id, FuelRecordCreate(**record_data))
            return asdict(record)
        raise ValueError(f"Unsupported action for producer: {action}")

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise RuntimeError("Cancel is not supported")


def build_agent_card(host: str, port: int) -> AgentCard:
    base_url = os.getenv("PRODUCER_AGENT_URL", f"http://localhost:{port}")
    return AgentCard(
        name="Fuel Producer Agent",
        description="Do write ops for vehicels and fuel recs.",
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
                id="create_vehicle",
                name="Craete vehicle",
                description='Accepts JSON: {"action":"create_vehicle","data":{...}}',
                tags=["fuel", "vehicle", "write"],
                examples=['{"action":"create_vehicle","data":{"brand":"Toyota","model":"Corolla","year":2020,"license_plate":"AA0001BB","fuel_type":"PETROL","tank_capacity":50,"initial_odometer":10000}}'],
            ),
            AgentSkill(
                id="create_fuel_record",
                name="Craete fuel rec",
                description='Accepts JSON: {"action":"create_fuel_record","data":{...}}',
                tags=["fuel", "record", "write"],
                examples=['{"action":"create_fuel_record","data":{"vehicle_id":"uuid","date":"2026-04-27","odometer":12345,"fuel_amount":20,"price_per_unit":56.2,"total_cost":1124,"is_full_tank":false}}'],
            ),
        ],
    )


def main() -> None:
    host = os.getenv("PRODUCER_HOST", "0.0.0.0")
    port = int(os.getenv("PRODUCER_PORT", "10020"))
    agent_card = build_agent_card(host, port)

    handler = DefaultRequestHandler(
        agent_executor=FuelProducerExecutor(),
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

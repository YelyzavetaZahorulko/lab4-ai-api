1. Запуск демо

### A2A Implementation in this repo

- `a2a_producer_agent.py` - A2A producer agent that exposes write skills:
  - `create_vehicle`
  - `create_fuel_record`
- `a2a_consumer_agent.py` - A2A consumer agent that exposes:
  - `list_vehicles`
  - `ensure_vehicle_and_refuel` (calls producer agent over A2A if vehicle is missing)
- `a2a_consumer_demo.py` - demo client that sends tasks to consumer agent.

### Run

1. Start REST API (`run.py` or your fuel tracking backend on `http://localhost:5002`)
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start producer agent:

```bash
python a2a_producer_agent.py
```

4. Start consumer agent:

```bash
python a2a_consumer_agent.py
```

5. Run integration demo:

```bash
python a2a_consumer_demo.py
```
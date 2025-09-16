from fastapi import FastAPI, HTTPException, Header, Depends
import os
from .analyzer import analyze_patient
from .planner import generate_diet_plan

API_KEY = os.environ.get("API_KEY", "change_me")

app = FastAPI(title="Ayur API", version="2.0")

def check_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return True


@app.post("/analyze", dependencies=[Depends(check_api_key)])
def analyze(patient: dict):
    try:
        return analyze_patient(patient)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/plan", dependencies=[Depends(check_api_key)])
def plan(p001: dict):
    try:
        return generate_diet_plan(p001)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

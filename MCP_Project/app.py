from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
from datetime import datetime

app = FastAPI(title="Supplier Scorecard MCP")

#pandas read csv with date parsing - we convert order_date, due_date, delivered_at to datetime
DF = pd.read_csv("data/po_lines.csv", parse_dates=["order_date","due_date","delivered_at"])


#Function to calculate KPIs by supplier 
#How this works in simple terms:
#1. Calculate On-Time Delivery Percentage (OTD%): Count how many deliveries were made on or before the due date, divide by total deliveries, and convert to percentage.
#2. Calculate Average Cycle Time (Avg Cycle Days): Find the average number of days between the order date and the delivery date.
#3. Calculate Defect Percentage (Defect%): Sum up all defects, divide by total quantity delivered, and convert to percentage.
#4. Calculate SLA Adherence Percentage (SLA Adherence%): For orders with SLA=1, count how many were delivered on or before the due date, divide by total SLA orders, and convert to percentage.
def _kpis(df):
    total = len(df)
    if total == 0:
        return dict(otd_pct=0.0, avg_cycle_days=0.0, defect_pct=0.0, sla_adherence_pct=0.0)
    on_time = (df["delivered_at"] <= df["due_date"]).sum()
    otd_pct = round(on_time/total*100, 1)
    cycle = (df["delivered_at"] - df["order_date"]).dt.days.mean()
    avg_cycle_days = round(float(cycle), 1)
    qty_sum = df["qty"].sum() or 0
    defect_pct = round((df["defects"].sum()/qty_sum*100), 2) if qty_sum else 0.0
    sla_df = df[df["sla"]==1]
    sla_adherence_pct = round(((sla_df["delivered_at"] <= sla_df["due_date"]).sum() / max(1,len(sla_df)))*100, 1)
    return dict(otd_pct=otd_pct, avg_cycle_days=avg_cycle_days, defect_pct=defect_pct, sla_adherence_pct=sla_adherence_pct)

#Function to generate actions based on KPIs
#Here, actions mean specific steps or strategies that a supplier can take to improve their performance based on the calculated KPIs.
#KPI's mean Key Performance Indicators, which are measurable values that indicate how well a supplier is performing in various areas.
#The various areas in this project are On-Time Delivery Percentage (OTD%), Defect Percentage (Defect%), SLA Adherence Percentage (SLA Adherence%), and Average Cycle Days (Avg Cycle Days).
#What this function is about:
#1. If OTD% is below 95%, suggest meeting with the vendor to discuss late root causes and adding a 1–2 day buffer to lead times.
#2. If Defect% is above 1.0%, recommend requiring an 8D corrective action and adding incoming QC sampling on the next lot.
#3. If SLA Adherence% is below 98%, advise tightening SLA definitions and escalation paths, with a monthly review.
#4. If Avg Cycle Days is above 10, propose splitting orders or pre-staging inventory to reduce cycle time.
#5. If none of the above conditions are met, suggest maintaining the current plan and monitoring monthly.

def _actions(k):
    acts = []
    if k["otd_pct"] < 95: acts.append("Meet vendor on late root causes; add 1–2 day buffer to lead times.")
    if k["defect_pct"] > 1.0: acts.append("Require 8D corrective action; add incoming QC sampling on next lot.")
    if k["sla_adherence_pct"] < 98: acts.append("Tighten SLA definitions + escalation path; review monthly.")
    if k["avg_cycle_days"] > 10: acts.append("Split orders or pre-stage inventory to reduce cycle time.")
    return acts or ["Maintain current plan; monitor monthly."]

#This class defines the structure of the request body for the API endpoint that retrieves KPIs for a supplier.
#It has two attributes:
#1. supplier: A string representing the name of the supplier for whom the KPIs are being requested.
#2. period: An optional string representing the time period (in "YYYY-MM" format) for which the KPIs are to be calculated. If not provided, KPIs will be calculated for all available data. 
class KPIReq(BaseModel):
    supplier: str
    period: str | None = None  # e.g., "2024-10"


#decorator to cleanly define a POST endpoint in the FastAPI application.
#the get_kpis function processes requests to retrieve KPIs for a specified supplier and time period.
@app.post("/get_kpis")
def get_kpis(req: KPIReq):
    d = DF.copy()
    d = d[d["supplier"].str.lower() == req.supplier.lower()]
    if req.period:
        y, m = req.period.split("-")
        d = d[(d["order_date"].dt.year==int(y)) & (d["order_date"].dt.month==int(m))]
    k = _kpis(d)
    return {"supplier": req.supplier, "period": req.period, "kpis": k}

#This class defines the structure of the request body for the API endpoint that retrieves improvement actions for a supplier.
#It has one attribute:
#1. supplier: A string representing the name of the supplier for whom the improvement actions are being requested.
class ActReq(BaseModel):
    supplier: str

#This endpoint processes requests to retrieve improvement actions for a specified supplier based on their KPIs.
@app.post("/get_actions")
def get_actions(req: ActReq):
    d = DF[DF["supplier"].str.lower() == req.supplier.lower()]
    k = _kpis(d)
    return {"supplier": req.supplier, "actions": _actions(k)}

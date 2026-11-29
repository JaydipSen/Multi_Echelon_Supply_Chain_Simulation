import streamlit as st
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Supply Chain Simulation Lab", page_icon="🌐", layout="wide")
st.title("🌐 Multi-Echelon Supply Chain Simulation & Resilience Lab")
st.caption("Demand uncertainty • Inventory • Capacity • Supplier disruptions • Cost • Service • Resilience")

st.markdown("""
Explore a simplified network **Supplier → Factory → Distribution Center → Customer**.
Use scenario analysis and Monte Carlo simulation to understand how demand, lead time, inventory policy,
capacity, disruption, and mitigation choices influence cost and customer service.
All default data are illustrative—not calibrated to an actual company.
""")

with st.expander("📘 Model structure & learning outcomes"):
    st.markdown("""
    **Learning outcomes:** trace material and inventory flows; examine demand variability; understand lead-time and
    capacity effects; compare lean and resilient policies; interpret service, cost, backlog and inventory KPIs;
    use Monte Carlo results to consider uncertainty rather than only a single run.

    **Model sequence:** stochastic demand is generated; customer orders are served from DC stock; backlog is carried;
    the DC replenishes toward a target; the factory produces within capacity; supplier availability is constrained
    during disruptions; replenishment pipelines are tracked; cost and KPI measures are accumulated.
    This is a teaching model with simplified echelon logic, not a calibrated digital twin.
    """)

st.sidebar.header("Simulation inputs")
T = st.sidebar.slider("Horizon (periods)", 12, 60, 24, 6)
seed = st.sidebar.number_input("Random seed", 1, 999999, 42)
runs = st.sidebar.slider("Monte Carlo replications", 20, 500, 100, 20)
mu = st.sidebar.number_input("Mean demand / period", 100, 100000, 1200, 100)
cv = st.sidebar.slider("Demand CV", 0.0, 0.8, 0.20, 0.05)
trend = st.sidebar.slider("Trend per period (%)", -2.0, 3.0, 0.5, 0.25)/100
season = st.sidebar.slider("Seasonality amplitude (%)", 0, 50, 15, 5)/100
season_period = st.sidebar.selectbox("Seasonality period", [4, 6, 12], index=2)

st.sidebar.subheader("Inventory, capacity, lead times")
dc_cover = st.sidebar.slider("DC target cover (periods)", 1.0, 8.0, 3.0, 0.5)
fg_cover = st.sidebar.slider("Factory FG target cover", 1.0, 8.0, 2.0, 0.5)
ss_pct = st.sidebar.slider("Safety stock (% of mean demand)", 0, 200, 50, 10)/100
dc_lt = st.sidebar.slider("Factory-to-DC lead time", 0, 6, 2)
sup_lt = st.sidebar.slider("Supplier-to-factory lead time", 0, 8, 3)
factory_cap = st.sidebar.number_input("Factory capacity / period", 100, 100000, 1500, 100)
supplier_cap = st.sidebar.number_input("Supplier capacity / period", 100, 100000, 1800, 100)
init_dc_cover = st.sidebar.slider("Initial DC stock cover", 0.0, 8.0, 3.0, 0.5)
init_fg_cover = st.sidebar.slider("Initial factory stock cover", 0.0, 8.0, 2.0, 0.5)

st.sidebar.subheader("Disruptions")
disrupt_p = st.sidebar.slider("Supplier disruption probability per period (%)", 0, 50, 8, 1)/100
disrupt_dur = st.sidebar.slider("Disruption duration (periods)", 1, 8, 2)
cap_loss = st.sidebar.slider("Capacity loss during disruption (%)", 0, 100, 70, 10)/100
transport_p = st.sidebar.slider("Transport/DC disruption probability (%)", 0, 30, 3, 1)/100
transport_loss = st.sidebar.slider("Shipment loss (%)", 0, 100, 40, 5)/100
expedite = st.sidebar.checkbox("Allow emergency expediting", True)
expedite_share = st.sidebar.slider("Emergency capacity (% supplier capacity)", 0, 100, 30, 10)/100

st.sidebar.subheader("Cost assumptions")
purchase_cost = st.sidebar.number_input("Supplier cost / unit", 1.0, 10000.0, 80.0, 5.0)
conversion_cost = st.sidebar.number_input("Production conversion / unit", 0.0, 10000.0, 25.0, 5.0)
hold_dc = st.sidebar.number_input("DC holding cost / unit / period", 0.0, 1000.0, 1.2, 0.2)
hold_fg = st.sidebar.number_input("Factory holding cost / unit / period", 0.0, 1000.0, 0.8, 0.2)
backorder_penalty = st.sidebar.number_input("Backorder penalty / unit / period", 0.0, 10000.0, 15.0, 1.0)
freight = st.sidebar.number_input("Transport cost / shipped unit", 0.0, 10000.0, 5.0, 1.0)
expedite_premium = st.sidebar.number_input("Expedite premium / unit", 0.0, 10000.0, 20.0, 5.0)

presets = {
    "Baseline": (1.0, 1.0, 1.0, False),
    "Severe disruption": (2.0, 0.75, 1.0, False),
    "Resilience investment": (0.5, 1.15, 1.5, True),
    "Lean inventory": (1.0, 1.0, 0.5, False),
    "Custom": (1.0, 1.0, 1.0, False)
}
scenario = st.sidebar.selectbox("Scenario", list(presets))
if scenario == "Custom":
    p_mult = st.sidebar.slider("Disruption multiplier", 0.0, 3.0, 1.0, 0.1)
    cap_mult = st.sidebar.slider("Capacity multiplier", 0.5, 1.5, 1.0, 0.05)
    ss_mult = st.sidebar.slider("Safety-stock multiplier", 0.0, 3.0, 1.0, 0.1)
    exp_on = st.sidebar.checkbox("Scenario expediting enabled", False)
else:
    p_mult, cap_mult, ss_mult, exp_on = presets[scenario]

def simulate(p, rng):
    T = p["T"]
    demand_list=[]; ship_list=[]; unmet_list=[]; dc_inv_list=[]; fg_inv_list=[]; backlog_list=[]
    prod_list=[]; sup_rcpt_list=[]; dc_rcpt_list=[]; sup_pipe_list=[]; dc_pipe_list=[]
    disrupted_list=[]; exp_units_list=[]; period_cost_list=[]
    supplier_pipe={}; dc_pipe={}; dc_inv=p["init_dc"]; fg=p["init_fg"]; backlog=0.; remaining_disruption=0
    purchase_units=production_total=transport_total=holding_total=penalty_total=exp_cost_total=0.
    total_demand=total_shipped=0.
    for t in range(T):
        base=p["mu"]*(1+p["trend"]*t)
        seasonal=1+p["season"]*np.sin(2*np.pi*t/p["season_period"])
        demand=float(max(0,round(rng.normal(base*seasonal,max(base*p["cv"],1)))))
        demand_list.append(demand); total_demand+=demand
        sup_rcpt=supplier_pipe.pop(t,0.)
        dc_rcpt=dc_pipe.pop(t,0.)
        sup_rcpt_list.append(sup_rcpt); dc_rcpt_list.append(dc_rcpt)
        fg+=sup_rcpt
        dc_inv+=dc_rcpt

        if remaining_disruption<=0 and rng.random()<p["disrupt_p"]:
            remaining_disruption=max(1,int(round(rng.normal(p["dur"],0.5))))
        disrupted=remaining_disruption>0
        if disrupted: remaining_disruption-=1
        disrupted_list.append(int(disrupted))

        request=demand+backlog
        shipped=min(dc_inv,request)
        dc_inv-=shipped
        backlog=max(0,request-shipped)
        if rng.random()<p["transport_p"]:
            lost=shipped*p["transport_loss"]
            shipped-=lost
            backlog+=lost
        ship_list.append(shipped); unmet_list.append(max(0,request-shipped))
        total_shipped+=shipped

        dc_target=p["mu"]*p["dc_cover"]+p["ss"]
        dc_position=dc_inv+sum(dc_pipe.values())-backlog
        dc_order=max(0,dc_target-dc_position)
        if dc_order>0:
            due=t+p["dc_lt"]
            dc_pipe[due]=dc_pipe.get(due,0)+dc_order

        fg_target=p["mu"]*p["fg_cover"]
        fg_position=fg+sum(supplier_pipe.values())
        prod_request=max(0,fg_target-fg_position)
        production=min(prod_request,p["factory_cap"]*p["cap_mult"])
        fg+=production; prod_list.append(production); production_total+=production

        material_need=production
        short=max(0,material_need-sup_rcpt)
        order=exp_units=0.
        if short>0:
            if disrupted:
                regular=p["supplier_cap"]*(1-p["cap_loss"])*p["cap_mult"]
                emergency=p["supplier_cap"]*p["exp_share"] if p["exp_on"] else 0
                order=min(short,regular+emergency)
                exp_units=max(0,order-regular)
            else:
                order=min(short,p["supplier_cap"]*p["cap_mult"])
            supplier_pipe[t+p["sup_lt"]]=supplier_pipe.get(t+p["sup_lt"],0)+order
        exp_units_list.append(exp_units)

        # Fulfill outstanding DC orders from available factory finished goods, earliest due first
        open_orders=sum(dc_pipe.values())
        dispatch=min(fg,open_orders)
        fg-=dispatch
        left=dispatch
        for due in sorted(dc_pipe):
            take=min(dc_pipe[due],left)
            dc_pipe[due]-=take
            left-=take
            if left<=1e-9: break
        dc_pipe={k:v for k,v in dc_pipe.items() if v>1e-6}

        hdc=max(dc_inv,0)*p["hold_dc"]; hfg=max(fg,0)*p["hold_fg"]
        pcost=order*p["purchase_cost"]; prcost=production*p["conversion_cost"]
        tcost=shipped*p["freight"]; bcost=backlog*p["backorder_penalty"]
        ecost=exp_units*p["exp_premium"]
        cost=hdc+hfg+pcost+prcost+tcost+bcost+ecost
        purchase_units+=order; transport_total+=tcost; holding_total+=hdc+hfg
        penalty_total+=bcost; exp_cost_total+=ecost
        period_cost_list.append(cost)
        dc_inv_list.append(dc_inv); fg_inv_list.append(fg); backlog_list.append(backlog)
        sup_pipe_list.append(sum(supplier_pipe.values())); dc_pipe_list.append(sum(dc_pipe.values()))

    df=pd.DataFrame({"Period":np.arange(1,T+1),"Demand":demand_list,"Shipments":ship_list,"Unmet Demand":unmet_list,
        "DC Inventory":dc_inv_list,"Factory FG Inventory":fg_inv_list,"Backlog":backlog_list,"Production":prod_list,
        "Supplier Receipts":sup_rcpt_list,"DC Receipts":dc_rcpt_list,"Supplier Pipeline":sup_pipe_list,"DC Pipeline":dc_pipe_list,
        "Disruption":disrupted_list,"Expedited Units":exp_units_list,"Period Cost":period_cost_list})
    total_cost=sum(period_cost_list)
    m={"Demand":total_demand,"Shipments":total_shipped,"Fill Rate":total_shipped/total_demand if total_demand else 1,
       "Total Cost":total_cost,"Purchase Cost":purchase_units*p["purchase_cost"],"Production Cost":production_total*p["conversion_cost"],
       "Transport Cost":transport_total,"Holding Cost":holding_total,"Backorder Penalty":penalty_total,"Expedite Cost":exp_cost_total,
       "Avg DC Inventory":np.mean(dc_inv_list),"Avg Factory Inventory":np.mean(fg_inv_list),"Avg Backlog":np.mean(backlog_list),
       "Max Backlog":max(backlog_list),"Disrupted Periods":sum(disrupted_list),"Expedited Units":sum(exp_units_list),
       "Inventory Turns Proxy":total_shipped/max(np.mean(dc_inv_list)+np.mean(fg_inv_list),1)}
    return df,m

def params_for(preset_values=None):
    pm,cm,sm,eo=preset_values if preset_values else (p_mult,cap_mult,ss_mult,exp_on)
    return {"T":T,"mu":mu,"cv":cv,"trend":trend,"season":season,"season_period":season_period,"dc_cover":dc_cover,
    "fg_cover":fg_cover,"ss":mu*ss_pct*sm,"dc_lt":dc_lt,"sup_lt":sup_lt,"factory_cap":factory_cap,"supplier_cap":supplier_cap,
    "cap_mult":cm,"disrupt_p":min(.95,disrupt_p*pm),"dur":disrupt_dur,"cap_loss":cap_loss,"transport_p":transport_p,
    "transport_loss":transport_loss,"exp_on":bool(expedite and eo),"exp_share":expedite_share,"purchase_cost":purchase_cost,
    "conversion_cost":conversion_cost,"hold_dc":hold_dc,"hold_fg":hold_fg,"backorder_penalty":backorder_penalty,
    "freight":freight,"exp_premium":expedite_premium,"init_dc":mu*init_dc_cover,"init_fg":mu*init_fg_cover}

params=params_for()
detail,metrics=simulate(params,np.random.default_rng(int(seed)))

# Monte Carlo simulation and scenario replications
mc=[]
for r in range(runs):
    _,m=simulate(params,np.random.default_rng(int(seed)+r+1000))
    m["Replication"]=r+1; mc.append(m)
mc=pd.DataFrame(mc)

st.subheader("📊 Executive KPI dashboard — one run")
kpi_cols=st.columns(5)
kpi_cols[0].metric("Fill rate",f"{metrics['Fill Rate']*100:.1f}%")
kpi_cols[1].metric("Total cost",f"{metrics['Total Cost']:,.0f}")
kpi_cols[2].metric("Avg DC inventory",f"{metrics['Avg DC Inventory']:,.0f}")
kpi_cols[3].metric("Avg backlog",f"{metrics['Avg Backlog']:,.0f}")
kpi_cols[4].metric("Disrupted periods",f"{metrics['Disrupted Periods']}")

st.subheader("1. Demand, shipments, inventory and backlog")
fig=go.Figure()
for col in ["Demand","Shipments","DC Inventory","Backlog"]:
    fig.add_trace(go.Scatter(x=detail["Period"],y=detail[col],name=col,mode="lines+markers"))
fig.update_layout(title="Demand/fulfillment and inventory state",xaxis_title="Period",yaxis_title="Units")
st.plotly_chart(fig,use_container_width=True)

st.subheader("2. Material flows and pipeline")
flow=detail[["Period","Supplier Receipts","Production","DC Receipts","Shipments"]].melt(id_vars="Period",var_name="Flow",value_name="Units")
st.plotly_chart(px.line(flow,x="Period",y="Units",color="Flow",markers=True,title="Material-flow indicators"),use_container_width=True)
pipe=detail[["Period","Supplier Pipeline","DC Pipeline"]].melt(id_vars="Period",var_name="Pipeline",value_name="Units")
st.plotly_chart(px.area(pipe,x="Period",y="Units",color="Pipeline",title="Open order pipelines"),use_container_width=True)

st.subheader("3. Cost analytics")
costs=pd.DataFrame({"Cost Type":["Purchasing","Production","Transport","Holding","Backorder","Expediting"],
"Cost":[metrics["Purchase Cost"],metrics["Production Cost"],metrics["Transport Cost"],metrics["Holding Cost"],metrics["Backorder Penalty"],metrics["Expedite Cost"]]})
c1,c2=st.columns(2)
with c1: st.plotly_chart(px.pie(costs,values="Cost",names="Cost Type",title="Cost composition"),use_container_width=True)
with c2: st.plotly_chart(px.line(detail,x="Period",y="Period Cost",title="Period cost profile"),use_container_width=True)
st.plotly_chart(px.line(detail,x="Period",y="Period Cost",title="Cost by period"),use_container_width=True)

st.subheader("4. Disruption and recovery")
dis_fig=go.Figure()
dis_fig.add_trace(go.Bar(x=detail["Period"],y=detail["Disruption"],name="Disruption indicator"))
dis_fig.add_trace(go.Scatter(x=detail["Period"],y=detail["Backlog"],name="Backlog",yaxis="y2"))
dis_fig.update_layout(title="Disruption periods and backlog",yaxis_title="Disruption (0/1)",yaxis2=dict(title="Backlog",overlaying="y",side="right"))
st.plotly_chart(dis_fig,use_container_width=True)
st.markdown("Interpret disruption results in context of lead times, inventory buffers, capacity and replenishment settings.")

st.subheader("5. Monte Carlo uncertainty")
summary=mc[["Fill Rate","Total Cost","Avg DC Inventory","Avg Backlog","Max Backlog","Disrupted Periods","Expedite Cost"]].describe(percentiles=[.05,.5,.95]).T
st.dataframe(summary,use_container_width=True)
m1,m2=st.columns(2)
with m1: st.plotly_chart(px.histogram(mc,x="Fill Rate",nbins=25,title="Fill-rate distribution"),use_container_width=True)
with m2: st.plotly_chart(px.histogram(mc,x="Total Cost",nbins=25,title="Total-cost distribution"),use_container_width=True)
st.plotly_chart(px.scatter(mc,x="Total Cost",y="Fill Rate",color="Disrupted Periods",size="Avg Backlog",title="Cost–service–disruption trade-off"),use_container_width=True)
percentile_rows=[]
for col in ["Fill Rate","Total Cost","Avg DC Inventory","Avg Backlog","Max Backlog","Disrupted Periods"]:
    percentile_rows.append({"Metric":col,"Mean":mc[col].mean(),"Median":mc[col].median(),"5th percentile":mc[col].quantile(.05),"95th percentile":mc[col].quantile(.95)})
st.dataframe(pd.DataFrame(percentile_rows),use_container_width=True,hide_index=True)

st.subheader("6. Scenario comparison")
scenario_names=["Baseline","Severe disruption","Resilience investment","Lean inventory"]
scenario_rows=[]
for name in scenario_names:
    ps=params_for(presets[name])
    vals=[]
    for r in range(min(100,max(20,runs))):
        _,mm=simulate(ps,np.random.default_rng(int(seed)+r+4000))
        vals.append(mm)
    sdf=pd.DataFrame(vals)
    scenario_rows.append({"Scenario":name,"Mean Fill Rate":sdf["Fill Rate"].mean(),"Mean Cost":sdf["Total Cost"].mean(),
    "Mean Backlog":sdf["Avg Backlog"].mean(),"Mean DC Inventory":sdf["Avg DC Inventory"].mean(),
    "Mean Expedite Cost":sdf["Expedite Cost"].mean(),"Mean Disrupted Periods":sdf["Disrupted Periods"].mean()})
sc=pd.DataFrame(scenario_rows)
s1,s2=st.columns(2)
with s1: st.plotly_chart(px.bar(sc,x="Scenario",y="Mean Fill Rate",color="Scenario",title="Mean fill rate by scenario"),use_container_width=True)
with s2: st.plotly_chart(px.bar(sc,x="Scenario",y="Mean Cost",color="Scenario",title="Mean cost by scenario"),use_container_width=True)
st.plotly_chart(px.scatter(sc,x="Mean Cost",y="Mean Fill Rate",size="Mean DC Inventory",color="Scenario",hover_data=["Mean Backlog","Mean Expedite Cost"],title="Scenario cost-service frontier"),use_container_width=True)
st.dataframe(sc,use_container_width=True,hide_index=True)

st.subheader("7. Inventory policy sensitivity")
covers=np.arange(1,7)
sens_rows=[]
for cover in covers:
    ps=dict(params);ps["dc_cover"]=float(cover)
    res=[]
    for r in range(min(50,runs)):
        _,mm=simulate(ps,np.random.default_rng(int(seed)+r+8000));res.append(mm)
    sdf=pd.DataFrame(res)
    sens_rows.append({"DC Target Cover":cover,"Fill Rate":sdf["Fill Rate"].mean(),"Cost":sdf["Total Cost"].mean(),
    "Average Inventory":sdf["Avg DC Inventory"].mean(),"Backlog":sdf["Avg Backlog"].mean()})
sens=pd.DataFrame(sens_rows)
s1,s2=st.columns(2)
with s1: st.plotly_chart(px.line(sens,x="DC Target Cover",y="Fill Rate",markers=True,title="Inventory target vs fill rate"),use_container_width=True)
with s2: st.plotly_chart(px.line(sens,x="DC Target Cover",y="Cost",markers=True,title="Inventory target vs cost"),use_container_width=True)
st.dataframe(sens,use_container_width=True,hide_index=True)

st.subheader("8. Simulation detail and exports")
st.dataframe(detail,use_container_width=True,hide_index=True)
st.download_button("Download single-run time series CSV",detail.to_csv(index=False).encode(),"simulation_timeseries.csv","text/csv")
st.download_button("Download Monte Carlo results CSV",mc.to_csv(index=False).encode(),"monte_carlo_results.csv","text/csv")
st.download_button("Download scenario comparison CSV",sc.to_csv(index=False).encode(),"scenario_comparison.csv","text/csv")

st.subheader("🧠 Managerial discussion prompts")
st.markdown("""
- How does demand CV change service and backlog?
- Is increasing inventory cover always the best response to disruption?
- What is the trade-off between resilience investment, inventory, and total cost?
- How do lead times affect the system's ability to recover?
- Compare the mean with the 5th/95th percentile outcomes. What does tail risk add?
- Which mitigation strategy appears robust under the tested scenarios?
- What additional data and model features would be required before treating this as a company digital twin?
""")

st.warning("""
**Limitations:** This is a simplified educational simulation. Pipeline and factory/DC logic are approximate; supplier receipts
are treated as a material/production-input proxy. It omits explicit multi-product BOMs, multiple suppliers,
stochastic lead times, routing, correlated disruptions, facility-specific capacity, detailed order tracking,
and calibrated company data. Validate assumptions before operational use.
""")

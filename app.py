import streamlit as st
import numpy as np
import pandas as pd

st.set_page_config(page_title='Supply Chain Scenario Tester', layout='wide')
st.title('KEMSA | Supply Chain Scenario Tester')
st.caption('Engineering proof of concept — synthetic data, not an official KEMSA system')
st.warning('Illustrative single-product model. Not validated for procurement or clinical decisions.')

with st.sidebar:
    st.header('Baseline assumptions')
    monthly = st.number_input('Monthly demand (units)', 100, 100000, 1000, 100)
    initial = st.number_input('Opening inventory (units)', 0, 1000000, 6000, 500)
    baseline_lead = st.slider('Baseline replenishment lead time (days)', 10, 300, 250)
    budget = st.number_input('Annual purchasing budget (KES)', 0, 1000000000, 1500000, 10000)
    cost = st.number_input('Unit purchase cost (KES)', 1, 100000, 100)
    safety = st.slider('Safety stock (days)', 0, 90, 30)
    variability = st.slider('Daily demand variability (%)', 0, 100, 25)
    st.header('Intervention scenario')
    reduction = st.slider('Purchasing budget reduction (%)', 0, 80, 20)
    lead = st.slider('Scenario replenishment lead time (days)', 10, 300, 150)
    growth = st.slider('Demand increase (%)', 0, 100, 10)

DAYS = 365
TRIALS = 100

def simulate(lead_time, annual_budget, demand_multiplier, seed=42):
    rng = np.random.default_rng(seed)
    mean = monthly / 30 * demand_multiplier
    target = int(np.ceil(mean * (lead_time + safety)))
    histories, metrics = [], []
    for _ in range(TRIALS):
        demand = np.maximum(0, np.rint(rng.normal(mean, mean * variability / 100, DAYS))).astype(int)
        stock, remaining, pending = int(initial), int(annual_budget), {}
        served = shortage_days = spent = 0
        inventory = []
        for day, requested in enumerate(demand):
            stock += pending.pop(day, 0)
            fulfilled = min(stock, int(requested))
            stock -= fulfilled
            served += fulfilled
            shortage_days += int(fulfilled < requested)
            # Weekly order review; outstanding orders count toward inventory position.
            if day % 7 == 0 and day + lead_time < DAYS:
                quantity = min(max(0, target - stock - sum(pending.values())), remaining // cost)
                if quantity:
                    pending[day + lead_time] = pending.get(day + lead_time, 0) + quantity
                    remaining -= quantity * cost
                    spent += quantity * cost
            inventory.append(stock)
        total = demand.sum()
        metrics.append([100 * served / total if total else 100, 100 * shortage_days / DAYS, spent, np.mean(inventory) * cost, int(shortage_days > 0)])
        histories.append(inventory)
    result = np.mean(metrics, axis=0)
    return result, np.mean(histories, axis=0), target * cost

base, b_history, b_target = simulate(baseline_lead, budget, 1)
case, c_history, c_target = simulate(lead, int(budget * (1-reduction/100)), 1+growth/100)
cols = st.columns(4)
cols[0].metric('Unit fill rate', f'{case[0]:.1f}%', f'{case[0]-base[0]:+.1f} pp')
cols[1].metric('Days with unmet demand', f'{case[1]:.1f}%', f'{case[1]-base[1]:+.1f} pp', delta_color='inverse')
cols[2].metric('Mean on-hand inventory value', f'KES {case[3]:,.0f}', f'{case[3]-base[3]:+,.0f}')
cols[3].metric('Probability of any shortage', f'{case[4]*100:.0f}%')
st.subheader('Inventory trajectory — mean of 100 simulations')
st.line_chart(pd.DataFrame({'Baseline':b_history,'Intervention':c_history}, index=pd.RangeIndex(1,DAYS+1,name='Day')))
st.subheader('Scenario comparison')
comparison = pd.DataFrame({'Metric':['Unit fill rate (%)','Days with unmet demand (%)','Purchasing expenditure (KES)','Mean on-hand inventory value (KES)','Probability of any shortage (%)','Target inventory position value (KES)'], 'Baseline':[base[0],base[1],base[2],base[3],base[4]*100,b_target], 'Intervention':[case[0],case[1],case[2],case[3],case[4]*100,c_target]})
st.dataframe(comparison.style.format({'Baseline':'{:,.2f}','Intervention':'{:,.2f}'}), hide_index=True, use_container_width=True)
st.download_button('Download scenario results (CSV)', comparison.to_csv(index=False), 'scenario_results.csv','text/csv')
st.subheader('Suggested investigations')
if case[0] < 95: st.write('• Investigate replenishment lead times, opening stock and available purchasing budget.')
if case[0] < base[0]: st.write('• The intervention reduces simulated service performance; compare alternative parameter combinations.')
if c_target < b_target: st.write('• A lower target inventory position may reduce capital tied up in inventory and outstanding orders.')
if reduction: st.write('• Test alternative purchasing budgets to identify a feasible service-level trade-off.')
with st.expander('Model assumptions and limitations'):
    st.write('Single commodity, one warehouse, 365 days, weekly ordering, fixed lead times, stochastic daily demand, no backorders, no initial outstanding orders, no expiry or transport model. Budget is a purchasing cap, not a model of donor funding or cash flow. Unit fill rate is fulfilled units divided by requested units, not KEMSA’s official order fill rate. Inventory value is a proxy, not total working capital. Target inventory position is expected lead-time demand plus safety stock. All inputs are illustrative. Results require calibration and validation before operational use.')

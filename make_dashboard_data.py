# Run once, in the notebook folder, after the notebook: python make_dashboard_data.py
import json
import pandas as pd

o = pd.read_csv('orders_clean.csv', parse_dates=['created_ist'])
r = pd.read_csv('refunds_clean.csv')
stores = pd.read_csv('stores.csv')
exp = pd.read_csv('experiment_assignment.csv')
rider = pd.read_csv('cost_rider_by_hour.csv').set_index('hour')['rider_cost_per_order']
cost = json.load(open('cost_sheet.json'))

hr = o['created_ist'].dt.hour
o['refund'] = -o['order_id'].map(r.set_index('order_id')['gmv']).fillna(0)
o['group'] = o['customer_id'].map(exp.set_index('customer_id')['experiment_group']).fillna('not assigned')
o['margin'] = (cost['gross_margin_on_goods'] * (o['gmv'] - o['discount']) + o['delivery_fee']
               - hr.map(rider) - cost['packaging_cost_per_order'])

# Night store cost: each city's cost for a night is shared by that city's night orders
o['date'] = o['created_ist'].dt.date
night = (hr < 4) & (o['created_ist'] >= '2026-09-28')
per_city = stores[stores['night_enabled']].groupby('city').size() * cost['night_store_cost_per_store_per_night_inr']
n_orders = o[night].groupby(['city', 'date'])['order_id'].transform('size')
o.loc[night, 'margin'] -= o.loc[night, 'city'].map(per_city) / n_orders

o['on_time'] = (o['delivered_minutes'] <= o['promised_minutes']).astype(int)
cols = ['order_id', 'customer_id', 'store_id', 'city', 'created_ist', 'group', 'gmv', 'refund', 'margin', 'on_time']
o[cols].round({'margin': 4}).to_csv('dashboard_data.csv.gz', index=False)
print('Saved dashboard_data.csv.gz', len(o), 'rows')

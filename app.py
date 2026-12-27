import pandas as pd
import streamlit as st

st.set_page_config(page_title='Zippto Night Owl', layout='wide')


@st.cache_data
def load():
    d = pd.read_csv('dashboard_data.csv.gz', parse_dates=['created_ist'])
    h = d['created_ist'].dt.hour
    d['hour_band'] = pd.cut(h, [-1, 3, 5, 21, 23], labels=['Night 00-04', '04-06', '06-22', '22-24']).astype(str)
    d['week'] = d['created_ist'].dt.to_period('W').dt.start_time.dt.strftime('%Y-%m-%d')
    return d


def kpis(x):
    per_customer = x['customer_id'].value_counts()
    return {'Orders': len(x), 'GMV': x['gmv'].sum(), 'Net GMV': x['gmv'].sum() - x['refund'].sum(),
            'AOV': x['gmv'].mean(), 'Margin per order': x['margin'].mean(),
            'Repeat rate %': 100 * (per_customer >= 2).mean(),
            'On-time %': 100 * x['on_time'].mean()}


def table(x, by):
    return pd.DataFrame({k: kpis(g) for k, g in x.groupby(by)}).T.rename_axis(by).round(2)


data = load()
st.title('Zippto Night Owl dashboard')

# Filters
st.sidebar.header('Filters')
filtered = data
for col, label in [('city', 'City'), ('hour_band', 'Hour band'), ('week', 'Week starting'), ('group', 'Experiment group')]:
    options = sorted(data[col].unique())
    default = [w for w in options if w >= '2026-09-28'] if col == 'week' else options
    chosen = st.sidebar.multiselect(label, options, default=default)
    filtered = filtered[filtered[col].isin(chosen)]

if filtered.empty:
    st.warning('No orders match these filters.')
    st.stop()

overview, experiment, drill, extra = st.tabs(['Overview', 'Experiment', 'Drill-down', 'Margin build-up & forecast'])

with overview:
    k = kpis(filtered)
    cols = st.columns(4)
    for i, (name, value) in enumerate(k.items()):
        money = name in ('GMV', 'Net GMV', 'AOV', 'Margin per order')
        text = f'₹{value:,.2f}' if money else (f'{value:,}' if name == 'Orders' else f'{value:.2f}%')
        cols[i % 4].metric(name, text)
    weekly = table(filtered, 'week')
    for metric in ['Orders', 'GMV', 'AOV', 'Margin per order', 'Repeat rate %', 'On-time %']:
        st.subheader(f'{metric} by week')
        st.line_chart(weekly[metric])
    st.subheader('Margin per order by city')
    st.bar_chart(table(filtered, 'city')['Margin per order'])
    st.subheader('Margin per order by hour band')
    st.bar_chart(table(filtered, 'hour_band')['Margin per order'])
    st.caption('Night store cost is shared across each city\'s night orders for that night. '
               'Repeat rate = customers with 2+ orders within the current selection.')

with experiment:
    st.write('Full experiment results since launch (the sidebar filters do not change these).')
    st.dataframe(pd.read_csv('m4_effect.csv'), hide_index=True)
    w = pd.read_csv('m4_weekly.csv').set_index('week')
    st.subheader('Night orders per assigned user, by week')
    st.line_chart(w[['control', 'free_delivery']])
    st.subheader('Lift % by week (novelty check)')
    st.bar_chart(w['lift_pct'])

with drill:
    city = st.selectbox('1. Pick a city', sorted(filtered['city'].unique()))
    in_city = filtered[filtered['city'] == city]
    st.dataframe(table(in_city, 'store_id'))
    store = st.selectbox('2. Pick a store', sorted(in_city['store_id'].unique()))
    st.write('3. Latest orders of this store (up to 500)')
    st.dataframe(in_city[in_city['store_id'] == store].sort_values('created_ist', ascending=False).head(500),
                 hide_index=True)

with extra:
    st.write('These results cover the full period since launch (the sidebar filters do not change them).')
    st.subheader('Margin build-up per order (₹)')
    st.dataframe(pd.read_csv('m2_waterfall.csv'), hide_index=True)
    st.subheader('By city')
    st.dataframe(pd.read_csv('m2_waterfall_city.csv'), hide_index=True)
    st.subheader('Weekly free-delivery effect with 95% confidence interval')
    st.line_chart(pd.read_csv('m4_weekly_ci.csv').set_index('week')[['diff', 'ci_low', 'ci_high']])
    st.subheader('Day orders: night users compared with other users')
    st.dataframe(pd.read_csv('bonus_day_orders.csv'), hide_index=True)
    st.subheader('Night orders: actual and 4-week forecast')
    actual = pd.read_csv('bonus_night_actual.csv', parse_dates=['date']).set_index('date')
    future = pd.read_csv('bonus_forecast.csv', parse_dates=['date']).set_index('date')
    st.line_chart(pd.concat([actual, future]))

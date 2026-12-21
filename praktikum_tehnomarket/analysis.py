from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

root = Path(__file__).resolve().parent
data = root / 'data'
charts = root / 'graphs'
charts.mkdir(exist_ok=True)
pd.set_option('display.width', 180, 'display.max_columns', 25)


o = pd.read_csv(data/'orders.csv', sep=';', decimal=',', encoding='utf-8-sig')
c = pd.read_csv(data/'customers.csv', encoding='utf-8-sig')
p = pd.read_excel(data/'products.xlsx', sheet_name='Товары')
r = pd.read_csv(data/'returns.csv', encoding='utf-8-sig')
for name, df in zip(['Заказы','Клиенты','Товары','Возвраты'], [o,c,p,r]):
    print(name, df.shape, df.head(), df.dtypes, sep='\n')
o.info()
print(o.describe())

print('Дубли заказов и клиентов', o.duplicated().sum(), c.duplicated().sum())
o, c = o.drop_duplicates().copy(), c.drop_duplicates().copy()
print('Ошибки количества', (o.Количество <= 0).sum())
o = o.loc[o.Количество > 0].copy()
s = o.Дата.copy()
o['Дата'] = pd.to_datetime(s.where(s.str.contains('-')), format='%Y-%m-%d').fillna(
    pd.to_datetime(s.where(~s.str.contains('-')), format='mixed', dayfirst=True))
for col in ['Дата_рождения','Дата_регистрации']:
    c[col] = pd.to_datetime(c[col])
o['customer_id'] = o.customer_id.astype('Int64')
o['Скидка_процент'] = o.Скидка_процент.fillna(0).astype(int)
c['Пол'] = c.Пол.fillna('Не указан')
c['Город'] = c.Город.str.strip().str.title()
p['Бренд'] = p.Бренд.str.rstrip()
p['Себестоимость'] = p.Себестоимость.fillna(p.groupby('Категория').Себестоимость.transform('median'))
print('После очистки', o.shape, c.shape, p.isna().sum())

x = o.merge(p.drop(columns='Цена'), how='left', on='product_id', validate='m:1')
assert x.Себестоимость.notna().all() and x.order_id.is_unique
x['Выручка'] = x.Количество*x.Цена*(1-x.Скидка_процент/100)
x['Прибыль'] = x.Выручка-x.Себестоимость*x.Количество
x['Год'], x['Месяц'] = x.Дата.dt.year, x.Дата.dt.month
online = x[(x.Канал=='Онлайн') & (x.Скидка_процент>0)].sort_values('Выручка', ascending=False).head(10)
print(online)

cat = x.groupby('Категория').agg(Выручка=('Выручка','sum'), Заказы=('order_id','nunique'),
    Скидка=('Скидка_процент','mean'), Прибыль=('Прибыль','sum')).sort_values('Выручка',ascending=False)
cat['Скидка'] /= 100
channels = x.groupby('Канал').Выручка.sum().sort_values(ascending=False)
total, profit = x.Выручка.sum(), x.Прибыль.sum()
avg = x.groupby('order_id').Выручка.sum().mean()
print(cat, channels, total, profit, avg, sep='\n')

x = x.merge(c, on='customer_id', how='left', validate='m:1')
x[['Город','Сегмент']] = x[['Город','Сегмент']].fillna('Без привязки')
cities = x.groupby('Город').Выручка.sum().sort_values(ascending=False)
seg = x.groupby('Сегмент').agg(Выручка=('Выручка','sum'), Заказы=('order_id','nunique'), Чек=('Выручка','mean'))
print(cities.drop('Без привязки',errors='ignore').head(), seg, sep='\n')

pivot = pd.pivot_table(x,index='Категория',columns='Канал',values='Выручка',aggfunc='sum',fill_value=0)
ret = r.merge(x, on='order_id',how='left',validate='m:1')
ret['Сумма'] = ret.Количество_возврата*ret.Цена*(1-ret.Скидка_процент/100)
valid = ret.dropna(subset=['Дата'])
rate = valid.order_id.nunique()/x.order_id.nunique()
def units(key):
    return ret.groupby(key,dropna=False).Количество_возврата.sum().sort_values(ascending=False)
keys = ['product_id','Наименование']
topret = valid.groupby(keys).agg(Возвраты=('return_id','size'),Единицы=('Количество_возврата','sum')).nlargest(5,'Возвраты')
print(pivot,units('Категория'),units('Причина'),topret,rate,len(ret)-len(valid),ret.Сумма.sum(),sep='\n')

month = x.set_index('Дата').Выручка.resample('ME').sum().to_frame()
month['Среднее за 3 мес.'] = month.Выручка.rolling(3).mean()
quarter = month.Выручка.groupby(month.index.to_period('Q')).sum()
print(month, quarter, month.Выручка.idxmax(),month.Выручка.idxmin(),sep='\n')

abc = x.groupby(keys).Выручка.sum().sort_values(ascending=False).reset_index()
def plot_file(name,title,xlabel='',ylabel=''):
    plt.title(title,loc='left',pad=16,fontweight='bold')
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.tight_layout()
    plt.savefig(charts/name,dpi=160,bbox_inches='tight')
    plt.close()

blue, teal = '#19446A','#10847D'
plt.figure(figsize=(11,5))
bars = plt.bar(cat.index,cat.Выручка/1e6,color=[teal]+[blue]*(len(cat)-1))
plt.bar_label(bars,fmt='%.1f',padding=3)
plt.ylim(0,115)
plot_file('categories.png','Смартфоны лидируют по выручке','Категория','Выручка, млн ₽')
fig, ax = plt.subplots(figsize=(11,5))
for col,color in zip(month,[blue,teal]):
    ax.plot(month.index,month[col]/1e6,label=col,color=color,marker='o',ms=4)
ax.set_xticks(month.index[::2],month.index[::2].strftime('%m.%Y'),rotation=30)
ax.grid(axis='y',alpha=.2)
ax.legend()
plot_file('months.png','Выручка за 2023–2024 годы','Месяц','Млн ₽')
plt.figure(figsize=(7,5))
plt.pie(channels,labels=channels.index,autopct='%.1f%%',colors=[blue,teal],
        textprops={'fontsize':12},pctdistance=.68)
for t in plt.gca().texts:
    if '%' in t.get_text():
        t.set_color('white')
plot_file('channels.png','Доля каналов в выручке')
top = abc.head(10).iloc[::-1]
plt.figure(figsize=(10,6))
bars = plt.barh(top.Наименование+' · '+top.product_id.astype(str),top.Выручка/1e6,color=blue)
plt.bar_label(bars,fmt='%.2f',padding=4)
plt.xlim(0,top.Выручка.max()/1e6*1.16)
plot_file('top.png','Десять товаров с наибольшей выручкой','Выручка, млн ₽','Товар и код')

swap = s.str.contains('-') & (o.Дата.dt.day<=12)
alt = o.Дата.copy()
alt.loc[swap] = pd.to_datetime(s[swap],format='%Y-%d-%m')
control = x.assign(Дата=alt.to_numpy())
month['При перестановке дат'] = control.set_index('Дата').Выручка.resample('ME').sum()
print('Изменено дат', (control.Дата!=x.Дата).sum(), month)
summary = pd.DataFrame({'Показатель':['Заказы','Выручка, ₽','Прибыль, ₽','Средний чек, ₽',
    'Доля заказов с возвратом','Стоимость возвратов, ₽','Выручка за вычетом возвратов, ₽'],
    'Значение':[len(x),total,profit,avg,rate,ret.Сумма.sum(),total-ret.Сумма.sum()]})
def export(tables):
    with pd.ExcelWriter(root/'otchet.xlsx',engine='openpyxl') as writer:
        for title, frame in tables.items():
            frame.to_excel(writer,sheet_name=title,index=False)
            ws = writer.sheets[title]
            ws.freeze_panes = 'B2'
            ws.auto_filter.ref = ws.dimensions
            ws.sheet_view.showGridLines = False
            ws.row_dimensions[1].height = 25
            for j,col in enumerate(ws.columns,1):
                label = str(col[0].value)
                width = max(len(str(cell.value)) for cell in col)
                ws.column_dimensions[get_column_letter(j)].width = min(95,max(14,width+5))
                for cell in col:
                    row = cell.row
                    leader = title=='По категориям' and row==2
                    color = '19446A' if row==1 else 'A6E5D5' if leader else 'EDF5FA' if row%2==0 else 'FFFFFF'
                    cell.fill = PatternFill('solid',fgColor=color)
                    cell.font = Font(name='Calibri',size=11,bold=row==1 or leader,color='FFFFFF' if row==1 else '163953')
                    if row==1:
                        continue
                    if label in ['Скидка','Доля','Накоплено'] or (title=='Когорты' and j>2) or (title=='Сводка' and row==6 and j==2):
                        cell.number_format = '0.00%'
                    elif cell.is_date:
                        cell.number_format = 'mm.yyyy'
                    elif isinstance(cell.value,(float,int)):
                        cell.number_format = '#,##0.00' if label in ['Выручка','Прибыль','Чек','Среднее за 3 мес.','При перестановке дат','Monetary','Магазин','Онлайн','Значение'] else '0'
            if title=='Сводка':
                ws['B2'].number_format='0'
            if title=='Выводы':
                from openpyxl.styles import Alignment
                for cell in ws['B'][1:]:
                    cell.alignment=Alignment(wrap_text=True,vertical='center')
                    ws.row_dimensions[cell.row].height=72

abc['Доля'] = abc.Выручка/total
abc['Накоплено'] = abc.Доля.cumsum()
abc['Класс'] = pd.cut(abc.Накоплено,[0,.8,.95,1.001],labels=list('ABC'))
print(abc,abc.groupby('Класс',observed=True).Доля.agg(['size','sum']))
# Оценки по третям распределения. Меньшая давность лучше.
end = x.Дата.max()+pd.Timedelta(days=1)
rfm = x.groupby('customer_id').agg(Recency=('Дата',lambda a:(end-a.max()).days),
    Frequency=('order_id','nunique'),Monetary=('Выручка','sum')).reindex(c.customer_id)
for field in ['Recency','Frequency','Monetary']:
    rank = rfm[field].rank(pct=True,ascending=field!='Recency')
    rfm[field[0]] = pd.cut(rank,[0,1/3,2/3,1],labels=[1,2,3]).astype('Int64')
rfm['Группа'] = 'Остальные'
rfm.loc[rfm.Frequency.isna(),'Группа']='Без покупок'
rfm.loc[rfm[['R','F','M']].sum(axis=1)==9,'Группа']='Лучшие'
rfm[['Frequency','Monetary']] = rfm[['Frequency','Monetary']].fillna(0)
rfm = rfm.sort_values('Monetary',ascending=False)
print(rfm,rfm.Группа.value_counts())


sizes = c.groupby(c.Дата_регистрации.dt.to_period('M')).size()
cohort = x.Дата_регистрации.dt.to_period('M')
period = x.Дата.dt.to_period('M')
age = (period.dt.year-cohort.dt.year)*12+period.dt.month-cohort.dt.month
active = x.groupby([cohort,age]).customer_id.nunique()
matrix = pd.DataFrame({'Клиенты':sizes})
for k in range(1+(period.max()-sizes.index.min()).n):
    matrix[f'М+{k}'] = [active.get((g,k),0)/n if period.min()<=g+k<=period.max() else None
                        for g,n in sizes.items()]
matrix.index = matrix.index.astype(str)
matrix.index.name='Регистрация'
print(matrix,'Заказов до регистрации', (x.Дата<x.Дата_регистрации).sum())

a = abc[abc.Класс=='A']
notes = {
    '4. Продажи': f'Смартфоны принесли 100,60 млн ₽ из {total/1e6:.2f} млн ₽. На онлайн приходится {channels.iloc[0]/total:.1%} продаж, средний чек по всем каналам — {avg:,.0f} ₽.',
    '5. Клиенты': 'Пермь опередила Уфу всего на 65 168 ₽. VIP лидируют по выручке, а у новых клиентов выше средний чек — 80 817 ₽. В общий итог включены 25 заказов без привязки к клиенту.',
    '6. Возвраты': f'Возвраты затронули {rate:.2%} заказов на сумму {ret.Сумма.sum()/1e6:.2f} млн ₽ по ценам со скидкой. Чаще всего возвращали смартфоны (105 штук), основная причина по всем категориям — повреждение при доставке (76 штук).',
    '7. Динамика': 'Пик пришёлся на июль 2024 года (24,98 млн ₽), минимум — на январь 2023 года (0,56 млн ₽). В IV квартале 2023 года выручка выросла на 77,7% к III кварталу, а в 2024 году упала на 33,8%. Устойчивый рост в конце года не подтверждается.',
    'Проверка дат': f'В основной серии ISO-даты прочитаны как ГГГГ-ММ-ДД. Если поменять день и месяц местами там, где это возможно, изменятся {(control.Дата!=x.Дата).sum()} дат и лидером станет октябрь 2024 года, как в задании. Это гипотеза о причине расхождения.',
    '10. Дополнительно': f'Группа A включает {len(a)} позиции и даёт {a.Доля.sum():.1%} выручки. У {(rfm.Группа=="Лучшие").sum()} клиентов все три оценки RFM максимальны. В среднем по доступным когортам в месяц регистрации покупали {matrix["М+0"].mean():.1%} клиентов, в следующий месяц — {matrix["М+1"].mean():.1%}.',
    'Методика': 'М+0 — месяц регистрации. Пустая ячейка означает период вне выгрузки, ноль — отсутствие покупок. Из когорт исключены 400 заказов до регистрации. RFM рассчитан по всем привязанным заказам на следующий день после последней продажи.'
}
report = '\n\n'.join(k+'\n'+v for k,v in notes.items())
print(report)
(root/'Выводы.txt').write_text(report,encoding='utf-8-sig')
assert len(x)==4177 and len(c)==600 and len(valid)==320
assert all(abs(v-total)<0.01 for v in [month.Выручка.sum(),cat.Выручка.sum(),seg.Выручка.sum(),pivot.values.sum()])
export({'Сводка':summary,'Выводы':pd.DataFrame(notes.items(),columns=['Раздел','Результат']),
        'По категориям':cat.reset_index(),'По месяцам':month.reset_index(),
        'Топ товаров':abc.head(10),'Каналы':channels.reset_index(),'Города':cities.reset_index(),
        'Сегменты':seg.reset_index(),'Категории и каналы':pivot.reset_index(),
        'Возвраты по категориям':units('Категория').reset_index(),
        'Причины возврата':units('Причина').reset_index(),'Топ возвратов':topret.reset_index(),
        'ABC':abc,'RFM':rfm.reset_index(),'Когорты':matrix.reset_index()})


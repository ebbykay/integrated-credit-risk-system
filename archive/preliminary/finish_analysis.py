import os,json,zipfile,warnings
import numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss,precision_score,recall_score
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.stats import norm
O='/mnt/data/final_project_outputs';D='/mnt/data/lendingclub_results';rng=np.random.default_rng(123)
pd.options.mode.chained_assignment=None
p=pd.read_csv(D+'/test_predictions.csv'); y=p.actual_default.to_numpy(); names=['Logistic Regression','Decision Tree','Random Forest','XGBoost']
# paired bootstrap on held-out test: uncertainty analysis, no selection/tuning
ix=rng.integers(0,len(y),(400,len(y)))
base=p['Logistic Regression_probability'].to_numpy();xgb=p['XGBoost_probability'].to_numpy()
auc_diff=[]; brier_diff=[]
for z in ix:
 yy=y[z]
 if yy.min()==yy.max():continue
 auc_diff.append(roc_auc_score(yy,xgb[z])-roc_auc_score(yy,base[z]))
 brier_diff.append(np.mean((yy-base[z])**2)-np.mean((yy-xgb[z])**2))
unc={'xgboost_minus_logistic_auc_difference':float(roc_auc_score(y,xgb)-roc_auc_score(y,base)),'auc_diff_bootstrap_95pct_ci':np.quantile(auc_diff,[.025,.975]).tolist(),'brier_improvement_xgboost_vs_logistic':float(np.mean((y-base)**2)-np.mean((y-xgb)**2)),'brier_improvement_bootstrap_95pct_ci':np.quantile(brier_diff,[.025,.975]).tolist(),'bootstrap_replicates':len(auc_diff)}
with open(O+'/uncertainty.json','w') as f:json.dump(unc,f,indent=2)
# Test diagnostics at fixed portfolio capacity; not tuning a threshold on test
rows=[]
for n in names:
 prob=p[n+'_probability'].to_numpy()
 for capacity in [.05,.10,.20,.30]:
  k=int(len(y)*capacity);chosen=np.argsort(prob)[-k:]
  rows.append({'model':n,'fraction_flagged':capacity,'number_flagged':k,'precision_among_flagged':float(y[chosen].mean()),'share_of_defaults_captured':float(y[chosen].sum()/y.sum()),'mean_predicted_pd_flagged':float(prob[chosen].mean())})
pd.DataFrame(rows).to_csv(O+'/risk_ranking_diagnostics.csv',index=False)
# Economic illustration: choose up to 2000 of 2017 test loans, equal unit principals, no actual profitability claims.
# fixed illustrative loss given default .80, performing net margin .12; optimization maximizes model expected margin.
# use XGBoost predicted probabilities, choose top expected margin with constraint average predicted PD <= threshold.
# All candidates available, fixed 2000 selections; simple LP MILP on first 6000 candidates for speed.
prob=xgb[:6000];actual=y[:6000]; gain=(1-prob)*.12-prob*.80
alloc=[]
for max_pd in [.15,.20,.25,.30]:
 # binary x, exactly 2000, risk budget on sum p <= max_pd*2000
 cons=LinearConstraint(np.vstack([np.ones(len(prob)),prob]),[2000,-np.inf],[2000,2000*max_pd])
 try:
  sol=milp(-gain,integrality=np.ones(len(prob)),bounds=Bounds(0,1),constraints=cons,options={'time_limit':12,'mip_rel_gap':.02})
  if sol.x is None:
   alloc.append({'max_average_pd':max_pd,'status':'infeasible_or_no_solution'});continue
  selected=sol.x>.5
  alloc.append({'max_average_pd':max_pd,'status':'feasible' if sol.success else 'feasible_not_proven_optimal','selected':int(selected.sum()),'mean_predicted_pd':float(prob[selected].mean()),'realized_default_fraction':float(actual[selected].mean()),'expected_net_margin_per_unit':float(gain[selected].mean()),'illustrative_realized_net_margin_per_unit':float(np.mean(np.where(actual[selected]==1,-.8,.12)))})
 except Exception as e:alloc.append({'max_average_pd':max_pd,'status':str(e)})
pd.DataFrame(alloc).to_csv(O+'/illustrative_optimization.csv',index=False)
# Full dataset monthly origination cohort outcomes, censoring-aware note: NOT event-time defaults
source='/mnt/data/accepted_2007_to_2018Q4.csv.gz'; c=[]
for ch in pd.read_csv(source,compression='gzip',usecols=['issue_d','loan_status'],chunksize=200000):
 ch=ch[ch.loan_status.isin(['Fully Paid','Charged Off'])].copy();ch['date']=pd.to_datetime(ch.issue_d,format='%b-%Y',errors='coerce');ch=ch.dropna(subset=['date']);ch['chargeoff']=(ch.loan_status=='Charged Off').astype('int8');g=ch.groupby('date').chargeoff.agg(['sum','count']);c.append(g)
g=pd.concat(c).groupby(level=0).sum().sort_index();g.columns=['charged_off','resolved'];g['resolved_cohort_chargeoff_rate']=g.charged_off/g.resolved;g.to_csv(O+'/monthly_cohort_resolved_rates.csv',index_label='origination_month')
# time series baseline mature cohorts 2010-2015: 1-step ahead forecast using trailing 3/12 month averages and last value
s=g.loc['2010-01':'2015-12','resolved_cohort_chargeoff_rate'];fr=[]
for i in range(24,len(s)):
 train=s.iloc[:i];obs=float(s.iloc[i]);
 for method,pred in [('last_month',float(train.iloc[-1])),('trailing_3m',float(train.iloc[-3:].mean())),('trailing_12m',float(train.iloc[-12:].mean()))]:fr.append({'month':s.index[i].strftime('%Y-%m'),'method':method,'forecast':pred,'observed_resolved_cohort_rate':obs,'absolute_error':abs(pred-obs)})
forecast=pd.DataFrame(fr);forecast.to_csv(O+'/time_series_backtest.csv',index=False)
forecast.groupby('method').absolute_error.agg(['mean','median','count']).rename(columns={'mean':'mae','median':'median_ae'}).to_csv(O+'/time_series_comparison.csv')
print('uncertainty',unc);print('optimization',alloc);print('time series',forecast.groupby('method').absolute_error.mean().to_dict());print('outputs',os.listdir(O))

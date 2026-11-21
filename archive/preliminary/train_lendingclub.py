import os,json,time,warnings
warnings.filterwarnings('ignore')
import numpy as np,pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from sklearn.metrics import roc_auc_score,average_precision_score,brier_score_loss,log_loss,precision_score,recall_score,f1_score
from sklearn.calibration import CalibratedClassifierCV
P='/mnt/data/accepted_2007_to_2018Q4.csv.gz'; OUT='/mnt/data/lendingclub_results';os.makedirs(OUT,exist_ok=True)
num=['loan_amnt','int_rate','installment','annual_inc','dti','fico_range_low','fico_range_high','revol_util','delinq_2yrs','inq_last_6mths','open_acc','pub_rec','total_acc','revol_bal']
cat=['term','emp_length','home_ownership','verification_status','purpose','application_type']
cols=['loan_status','issue_d']+num+cat
start=time.time(); chunks=[]; counts={}; yearly={}; rng=np.random.default_rng(42)
for j,ch in enumerate(pd.read_csv(P,compression='gzip',usecols=lambda c:c in cols,chunksize=250000,low_memory=False)):
  s=ch['loan_status'].fillna('MISSING').value_counts();
  for k,v in s.items():counts[k]=counts.get(k,0)+int(v)
  ch=ch[ch.loan_status.isin(['Fully Paid','Charged Off'])].copy()
  ch['issue_date']=pd.to_datetime(ch.issue_d,format='%b-%Y',errors='coerce');ch['year']=ch.issue_date.dt.year
  # sample at most ~20% resolved per chunk; cap later per period
  ch=ch.loc[rng.random(len(ch))<0.12]
  chunks.append(ch)
  print('read chunk',j+1,'elapsed',round(time.time()-start,1),flush=True)
df=pd.concat(chunks,ignore_index=True);del chunks
for c in num:df[c]=pd.to_numeric(df[c],errors='coerce')
for c in cat:df[c]=df[c].astype('string').fillna('Missing').astype(str)
df['y']=(df.loan_status=='Charged Off').astype(int)
# cap each partition to manageable count, keep chronological train/val/test
parts={'train':df[df.year.between(2009,2015)],'validation':df[df.year==2016],'test':df[df.year==2017]}
limits={'train':60000,'validation':18000,'test':18000}
for k,v in parts.items():
 if len(v)>limits[k]:parts[k]=v.sample(n=limits[k],random_state=42)
 print(k,len(parts[k]),'default_rate',round(parts[k].y.mean(),4),flush=True)
X={k:v[num+cat] for k,v in parts.items()};y={k:v.y for k,v in parts.items()}
prep=ColumnTransformer([('num',Pipeline([('imp',SimpleImputer(strategy='median')),('scale',StandardScaler())]),num),('cat',Pipeline([('imp',SimpleImputer(strategy='most_frequent')),('onehot',OneHotEncoder(handle_unknown='ignore',min_frequency=100))]),cat)],sparse_threshold=0.0)
Xt={k:None for k in parts};Xt['train']=prep.fit_transform(X['train']);Xt['validation']=prep.transform(X['validation']);Xt['test']=prep.transform(X['test']);print('prepared',Xt['train'].shape,round(time.time()-start,1),flush=True)
models={'Logistic Regression':LogisticRegression(max_iter=350,random_state=42),'Decision Tree':DecisionTreeClassifier(max_depth=7,min_samples_leaf=150,random_state=42),'Random Forest':RandomForestClassifier(n_estimators=45,max_depth=14,min_samples_leaf=35,n_jobs=4,random_state=42),'XGBoost':XGBClassifier(n_estimators=95,max_depth=4,learning_rate=0.06,subsample=0.85,colsample_bytree=0.85,objective='binary:logistic',eval_metric='logloss',tree_method='hist',n_jobs=4,random_state=42)}
rows=[]; preds={}
for name,m in models.items():
 t=time.time();m.fit(Xt['train'],y['train']);pv=m.predict_proba(Xt['validation'])[:,1];pt=m.predict_proba(Xt['test'])[:,1]
 for split,p in [('validation',pv),('test',pt)]:
  yy=y[split].to_numpy();pred=(p>=0.5).astype(int)
  rows.append({'model':name,'split':split,'n':len(yy),'default_rate':round(float(yy.mean()),5),'roc_auc':round(float(roc_auc_score(yy,p)),5),'pr_auc':round(float(average_precision_score(yy,p)),5),'brier':round(float(brier_score_loss(yy,p)),5),'log_loss':round(float(log_loss(yy,p)),5),'precision_at_0.5':round(float(precision_score(yy,pred,zero_division=0)),5),'recall_at_0.5':round(float(recall_score(yy,pred,zero_division=0)),5),'f1_at_0.5':round(float(f1_score(yy,pred,zero_division=0)),5)})
 preds[name]=pt
 print('TRAINED',name,'secs',round(time.time()-t,1),'test roc',rows[-1]['roc_auc'],'brier',rows[-1]['brier'],flush=True)
res=pd.DataFrame(rows);res.to_csv(OUT+'/model_comparison.csv',index=False)
pd.DataFrame({'issue_d':parts['test'].issue_d.to_numpy(),'actual_default':y['test'].to_numpy(),**{n+'_probability':v for n,v in preds.items()}}).to_csv(OUT+'/test_predictions.csv',index=False)
summary={'source_file':os.path.basename(P),'status_counts_full_file':counts,'sampling':'24% random sample of resolved rows from each 150k-row chunk, capped per time split; seed 42','features_numeric':num,'features_categorical':cat,'train_years':'2009-2015','validation_year':'2016','test_year':'2017','split_sizes':{k:len(v) for k,v in parts.items()},'split_default_rates':{k:float(v.y.mean()) for k,v in parts.items()},'elapsed_seconds':round(time.time()-start,1),'limitations':['Only Fully Paid and Charged Off outcomes; unresolved loan exclusion creates selection bias','No outcome-observation dates used to establish as-of training labels; historical deployment not proven','Predictors are selected as likely origination-time fields but require field-level availability verification','No hyperparameter search or probability calibration performed','US LendingClub loans cannot establish Ghana microfinance external validity']}
with open(OUT+'/audit_and_methods.json','w') as f:json.dump(summary,f,indent=2)
print(res.to_string(index=False),flush=True)
print('DONE',round(time.time()-start,1),flush=True)

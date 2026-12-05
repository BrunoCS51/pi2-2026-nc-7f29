from __future__ import annotations
import copy,hashlib,io,json,os,threading
from datetime import datetime,UTC
from pathlib import Path
import pandas as pd
from sqlalchemy import func,select,update
from sqlalchemy.orm import Session
from ..models import *
from ..core.config import RUNTIME
from Modulo_IA.contratos.pacote import InstitutionalPackage as RuntimePackage
from Modulo_IA.motor import MLP,classification_metrics,select_threshold

ROOT=Path(__file__).resolve().parents[3]; PACKAGE=ROOT/'Modulo_IA/institucional/oulad_v1'
_locks={};_guard=threading.Lock()
def _lock(t,p):
    with _guard:return _locks.setdefault((t,p),threading.Lock())
def _atomic(path,data):path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_bytes(data);os.replace(tmp,path)
def _hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def _partition(student,seed=42):
    v=int.from_bytes(hashlib.sha256(f'{seed}:{student}'.encode()).digest()[:8],'big')/2**64
    return 'train' if v<.70 else ('validation' if v<.85 else 'test')
def _identifier(value):
    if pd.isna(value):return ''
    number=pd.to_numeric(pd.Series([value]),errors='coerce').iloc[0]
    return str(int(number)) if pd.notna(number) and float(number).is_integer() else str(value).strip()
def _control_value(pkg,column,value):
    canonical=_identifier(value)
    return pkg.manifest.get('control_mappings',{}).get(column,{}).get(canonical,canonical)
def _load(path,architecture):m=MLP(architecture);m.load_npz(path);return m
def _save(model,path):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.stem+'.tmp.npz');model.save_npz(tmp);os.replace(tmp,path);return _hash(path)
def _current(db,t,kind):return db.scalar(select(ModelVersion).where(ModelVersion.institution_id==t,ModelVersion.kind==kind,ModelVersion.current.is_(True)))
def _ensure_models(db,t,pkg):
    result={}
    for kind in ('static','adaptive'):
        obj=_current(db,t,kind)
        if not obj:obj=ModelVersion(institution_id=t,kind=kind,version=1,artifact_path=str(PACKAGE/'model.npz'),checksum=pkg.manifest['artifacts']['model.npz'],current=True,trained_through_period=1,threshold=pkg.manifest['threshold'],risk_bands_json=json.dumps(pkg.manifest['risk_bands']));db.add(obj);db.flush()
        result[kind]=obj
    return result
def _active_import(db,t,p):return db.scalar(select(ImportBatch).where(ImportBatch.institution_id==t,ImportBatch.period_number==p,ImportBatch.state=='completed').order_by(ImportBatch.revision.desc()))
def _validation_roles(f,minimum,seed):
    mask=f.id_student.map(lambda x:int.from_bytes(hashlib.sha256(f'promotion:{seed}:{x}'.encode()).digest()[:8],'big')/2**64<.5);a,b=f[mask],f[~mask]
    return (a,b,True) if len(a)>=minimum and len(b)>=minimum and a._target.nunique()==2 and b._target.nunique()==2 else (f,f,False)
def _sample(recent,historical,seed):
    if historical.empty:return recent.copy()
    desired=min(len(recent),len(historical));groups=list(historical.groupby(['_target','code_module_code','code_presentation_code'],dropna=False,sort=True));raw=[desired*len(group)/len(historical) for _,group in groups];quotas=[min(len(group),int(value//1)) for value,(_,group) in zip(raw,groups)];remaining=desired-sum(quotas);order=sorted(range(len(groups)),key=lambda i:(raw[i]-quotas[i],len(groups[i][1])),reverse=True)
    while remaining:
        changed=False
        for index in order:
            if quotas[index]<len(groups[index][1]):quotas[index]+=1;remaining-=1;changed=True
            if remaining==0:break
        if not changed:break
    samples=[group.sample(n=quota,random_state=seed+index) for index,((_,group),quota) in enumerate(zip(groups,quotas)) if quota]
    history=pd.concat(samples,ignore_index=True) if samples else historical.iloc[:0].copy()
    return pd.concat([recent,history],ignore_index=True)
def _monitor(frame,pkg):
    if frame.empty:return None
    numeric=frame[pkg.features].apply(pd.to_numeric,errors='coerce');target=frame['_target'];variable=numeric.loc[:,numeric.nunique(dropna=True)>1]
    pearson=variable.corrwith(target,method='pearson').dropna().sort_values(key=lambda s:s.abs(),ascending=False) if target.nunique()>1 else pd.Series(dtype=float)
    spearman=variable.rank(method='average').corrwith(target.rank(method='average'),method='pearson').dropna().sort_values(key=lambda s:s.abs(),ascending=False) if target.nunique()>1 else pd.Series(dtype=float)
    matrix=variable.corr(method='pearson').abs();pairs=[]
    for i,left in enumerate(pkg.features):
        for right in pkg.features[i+1:]:
            if left not in matrix or right not in matrix:continue
            value=matrix.loc[left,right]
            if pd.notna(value) and value>=.70:pairs.append({'left':left,'right':right,'absolute_pearson':float(value)})
    return {'rows':len(frame),'class_distribution':{str(k):int(v) for k,v in target.value_counts().items()},'pearson':{k:float(v) for k,v in pearson.items()},'spearman':{k:float(v) for k,v in spearman.items()},'redundant_pairs':pairs}

def process_csv(db:Session,user,period:int,revision:int,content:bytes):
    digest=hashlib.sha256(content).hexdigest();old=db.scalar(select(ImportBatch).where(ImportBatch.institution_id==user.institution_id,ImportBatch.checksum==digest))
    if old:return {'id':old.id,'state':old.state,'rows':old.rows,'idempotent':True,'cycle':run_cycle(db,user,old)}
    latest=db.scalar(select(func.max(ImportBatch.period_number)).where(ImportBatch.institution_id==user.institution_id,ImportBatch.state=='completed'))
    if latest is not None and period>latest+1:raise ValueError('Importação fora de ordem')
    pkg=RuntimePackage(PACKAGE)
    try:frame=pd.read_csv(io.BytesIO(content))
    except Exception as exc:raise ValueError(f'CSV inválido: {exc}')
    if frame.empty and period!=29:raise ValueError('CSV vazio')
    pkg.matrix(frame)
    if pkg.manifest['period_column'] in frame and not frame[pkg.manifest['period_column']].eq(period).all():raise ValueError('Período do arquivo diverge do informado')
    artifact=RUNTIME/f'tenants/{user.institution_id}/imports/period_{period:02d}_r{revision}_{digest[:12]}.csv';_atomic(artifact,content)
    batch=ImportBatch(institution_id=user.institution_id,period_number=period,revision=revision,checksum=digest,state='completed',rows=len(frame),artifact_path=str(artifact));db.add(batch);db.flush()
    if not db.scalar(select(InstitutionalPackage).where(InstitutionalPackage.institution_id==user.institution_id,InstitutionalPackage.active.is_(True))):db.add(InstitutionalPackage(institution_id=user.institution_id,version=pkg.manifest['package_version'],manifest_json=json.dumps(pkg.manifest),checksum=_hash(PACKAGE/'manifest.json'),active=True))
    _ensure_models(db,user.institution_id,pkg)
    for _,row in frame.iterrows():
        sid=_identifier(row.id_student);code=_control_value(pkg,'code_module_code',row.code_module_code);pres=_control_value(pkg,'code_presentation_code',row.code_presentation_code)
        student=db.scalar(select(Student).where(Student.institution_id==user.institution_id,Student.external_id==sid))
        if not student:student=Student(institution_id=user.institution_id,external_id=sid);db.add(student);db.flush()
        course=db.scalar(select(Course).where(Course.institution_id==user.institution_id,Course.code==code,Course.presentation==pres))
        if not course:course=Course(institution_id=user.institution_id,code=code,presentation=pres);db.add(course);db.flush()
        enr=db.scalar(select(Enrollment).where(Enrollment.institution_id==user.institution_id,Enrollment.student_id==student.id,Enrollment.course_id==course.id))
        if not enr:enr=Enrollment(institution_id=user.institution_id,student_id=student.id,course_id=course.id);db.add(enr);db.flush()
        target=row.get(pkg.manifest['target'])
        if pd.notna(target):db.merge(Outcome(institution_id=user.institution_id,enrollment_id=enr.id,target_period=period+1,value=int(target),observed_at_period=period+1))
    db.commit()
    try:cycle=run_cycle(db,user,batch)
    except Exception as exc:
        db.rollback();run=db.scalar(select(CycleRun).where(CycleRun.institution_id==user.institution_id,CycleRun.period_number==period))
        if run:run.state='failed';run.error=str(exc);db.commit()
        raise
    return {'id':batch.id,'state':batch.state,'rows':batch.rows,'idempotent':False,'cycle':cycle}

def run_cycle(db:Session,user,batch:ImportBatch,fault_at=None):
    t,p=user.institution_id,batch.period_number;lock=_lock(t,p)
    if not lock.acquire(False):raise ValueError('Ciclo já está em processamento')
    try:
        run=db.scalar(select(CycleRun).where(CycleRun.institution_id==t,CycleRun.period_number==p))
        if run and run.state=='completed':return json.loads(run.marker_json)
        if not run:run=CycleRun(institution_id=t,period_number=p,state='processing');db.add(run)
        else:run.state='processing';run.error=None
        db.commit();pkg=RuntimePackage(PACKAGE);models=_ensure_models(db,t,pkg);frame=pd.read_csv(batch.artifact_path);evaluations={}
        if p>2:
            for kind in ('adaptive',):
                version_ids=select(ModelVersion.id).where(ModelVersion.institution_id==t,ModelVersion.kind==kind);preds=db.scalars(select(Prediction).where(Prediction.institution_id==t,Prediction.feature_period==p-1,Prediction.model_version_id.in_(version_ids))).all();ys=[];scores=[];test_y=[];test_scores=[]
                for pred in preds:
                    outcome=db.scalar(select(Outcome).where(Outcome.institution_id==t,Outcome.enrollment_id==pred.enrollment_id,Outcome.target_period==p,Outcome.observed_at_period<=p))
                    if outcome and outcome.value is not None:
                        ys.append(outcome.value);scores.append(pred.score);enrollment=db.get(Enrollment,pred.enrollment_id);student=db.get(Student,enrollment.student_id)
                        if _partition(student.external_id)=='test':test_y.append(outcome.value);test_scores.append(pred.score)
                if ys:
                    prior_version=db.get(ModelVersion,preds[0].model_version_id);metrics=classification_metrics(ys,scores,prior_version.threshold);metrics['scope']='operational_temporal_all_eligible';metrics['independent_test']=classification_metrics(test_y,test_scores,prior_version.threshold) if test_y else None;db.add(Evaluation(institution_id=t,period_number=p-1,model_kind=kind,metrics_json=json.dumps(metrics)));evaluations[kind]=metrics
        if fault_at=='after_evaluation':raise RuntimeError('falha sintética após avaliação')
        decision='initial_model_installed_no_prediction_until_next_period' if p==1 else 'initial_prediction_only';accepted=False;training=None;monitoring=None;adaptive=models['adaptive']
        if 3<=p<29:
            recent=pd.read_csv(_active_import(db,t,p-1).artifact_path);recent=recent.assign(_partition=recent['id_student'].map(_partition),_target=pd.to_numeric(recent[pkg.manifest['target']],errors='coerce'));train=recent.loc[(recent['_partition']=='train')&recent['_target'].notna()].copy();valid=recent.loc[(recent['_partition']=='validation')&recent['_target'].notna()].copy();cfg=pkg.manifest['promotion_policy'];reason=None
            monitor_frames=[train]
            if p-1<=9:
                for past in range(1,p-1):
                    imp=_active_import(db,t,past)
                    if imp:
                        mf=pd.read_csv(imp.artifact_path);mf=mf.assign(_partition=mf['id_student'].map(_partition),_target=pd.to_numeric(mf[pkg.manifest['target']],errors='coerce'));monitor_frames.append(mf.loc[(mf['_partition']=='train')&mf['_target'].notna()].copy())
                monitoring=_monitor(pd.concat(monitor_frames,ignore_index=True),pkg)
            if len(train)<cfg['minimum_recent_samples']:reason='insufficient_recent_training_samples'
            elif len(valid)<cfg['minimum_validation_samples']:reason='insufficient_recent_validation_samples'
            elif train._target.nunique()<2:reason='recent_training_missing_one_class'
            elif valid._target.nunique()<2:reason='recent_validation_missing_one_class'
            if reason:decision=reason
            else:
                histories=[]
                for past in range(1,p-1):
                    imp=_active_import(db,t,past)
                    if imp:
                        f=pd.read_csv(imp.artifact_path);f=f.assign(_partition=f['id_student'].map(_partition),_target=pd.to_numeric(f[pkg.manifest['target']],errors='coerce'));histories.append(f.loc[(f['_partition']=='train')&f['_target'].notna()].copy())
                historical=pd.concat(histories,ignore_index=True) if histories else train.iloc[:0];fit=_sample(train,historical,42+p);early,promotion,separated=_validation_roles(valid,cfg['minimum_promotion_samples'],42+p);current=_load(adaptive.artifact_path,pkg.manifest['architecture']);candidate=copy.deepcopy(current);x=pkg.matrix(fit,False);xe=pkg.matrix(early,False);xp=pkg.matrix(promotion,False);y=fit['_target'].to_numpy(int);ye=early['_target'].to_numpy(int);yp=promotion['_target'].to_numpy(int);hp=pkg.manifest['training_policy'];before=current.loss(xp,yp);result=candidate.fit(x,y,xe,ye,learning_rate=hp['learning_rate_retraining'],momentum=hp['momentum'],batch_size=hp['batch_size'],max_epochs=hp['max_epochs'],validation_loss_target=hp['validation_loss_target'],patience=hp['patience'],min_delta=hp['min_delta'],seed=42+p);after=candidate.loss(xp,yp);improvement=before-after;accepted=improvement>cfg['minimum_validation_improvement'];decision='promotion_validation_improved' if accepted else 'promotion_validation_not_improved_previous_retained';candidate_path=RUNTIME/f'tenants/{t}/models/candidates/period_{p:02d}.npz';candidate_hash=_save(candidate,candidate_path);training={'recent':len(train),'historical':len(fit)-len(train),'total':len(fit),'previous_loss':before,'candidate_loss':after,'improvement':improvement,'best_epoch':result.best_epoch,'epochs_run':result.epochs_run,'stop_reason':result.stop_reason,'validation_roles_separated':separated,'candidate_hash':candidate_hash}
                if fault_at=='before_promotion':raise RuntimeError('falha sintética antes da promoção')
                if accepted:
                    promotion_scores=candidate.predict_proba(xp);threshold=select_threshold(yp,promotion_scores);bands={'q30':float(pd.Series(promotion_scores).quantile(.3)),'q70':float(pd.Series(promotion_scores).quantile(.7))};final=RUNTIME/f'tenants/{t}/models/adaptive/version_{p-1:03d}.npz';final_hash=_save(candidate,final);db.execute(update(ModelVersion).where(ModelVersion.institution_id==t,ModelVersion.kind=='adaptive',ModelVersion.current.is_(True)).values(current=False));adaptive=ModelVersion(institution_id=t,kind='adaptive',version=p-1,artifact_path=str(final),checksum=final_hash,current=True,trained_through_period=p-1,threshold=threshold,risk_bands_json=json.dumps(bands));db.add(adaptive);db.flush();models['adaptive']=adaptive
        if p==29:decision='final_evaluation_only_no_retraining_or_prediction'
        predictions=0;eligible=frame[frame.get('eligible_for_prediction',pd.Series(1,index=frame.index)).eq(1)].copy()
        if 1<p<29:
            for kind in ('adaptive',):
                mv=models[kind];model=_load(mv.artifact_path,pkg.manifest['architecture']);scores=model.predict_proba(pkg.matrix(eligible));q=json.loads(mv.risk_bands_json)
                for (_,row),score in zip(eligible.iterrows(),scores):
                    student=db.scalar(select(Student).where(Student.institution_id==t,Student.external_id==_identifier(row.id_student)));course=db.scalar(select(Course).where(Course.institution_id==t,Course.code==_control_value(pkg,'code_module_code',row.code_module_code),Course.presentation==_control_value(pkg,'code_presentation_code',row.code_presentation_code)));enr=db.scalar(select(Enrollment).where(Enrollment.institution_id==t,Enrollment.student_id==student.id,Enrollment.course_id==course.id));band='baixo' if score<q['q30'] else ('medio' if score<q['q70'] else 'alto');db.add(Prediction(institution_id=t,enrollment_id=enr.id,feature_period=p,target_period=p+1,score=float(score),predicted_class=int(score>=mv.threshold),risk_band=band,model_version_id=mv.id));predictions+=1
        marker={'period':p,'evaluations':evaluations,'decision':decision,'accepted':accepted,'training':training,'attribute_monitoring':monitoring,'prediction_rows_per_model':predictions,'input_checksum':batch.checksum,'adaptive_version':models['adaptive'].version};run.state='completed';run.decision=decision;run.marker_json=json.dumps(marker);run.completed_at=datetime.now(UTC).replace(tzinfo=None);db.add(AuditLog(institution_id=t,user_id=user.id,action='cycle_completed',entity='cycle',entity_id=str(p),details=json.dumps(marker)));db.commit();return marker
    except Exception:db.rollback();raise
    finally:lock.release()

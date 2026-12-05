from __future__ import annotations
from pathlib import Path
from uuid import uuid4
from fastapi import Depends, FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse,StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select,inspect,text,func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .core.config import ALLOWED_ORIGINS, ROOT, require_secret
from .core.database import Base, engine, get_db
from .core.security import issue_token, verify_password,hash_password
from .models import *
from .schemas.api import *
from .services.auth import current_user, roles
from .services.cycle import process_csv

require_secret(); Base.metadata.create_all(engine)
if engine.url.get_backend_name()=='sqlite':
    with engine.begin() as connection:
        tables=inspect(connection).get_table_names()
        if 'imports' in tables and 'artifact_path' not in {c['name'] for c in inspect(connection).get_columns('imports')}:connection.execute(text('ALTER TABLE imports ADD COLUMN artifact_path TEXT'))
        if 'model_versions' in tables:
            columns={c['name'] for c in inspect(connection).get_columns('model_versions')}
            if 'threshold' not in columns:connection.execute(text('ALTER TABLE model_versions ADD COLUMN threshold FLOAT NOT NULL DEFAULT 0.5'))
            if 'risk_bands_json' not in columns:connection.execute(text("ALTER TABLE model_versions ADD COLUMN risk_bands_json TEXT NOT NULL DEFAULT '{}'"))
        if 'interventions' in tables:
            columns={c['name'] for c in inspect(connection).get_columns('interventions')}
            additions={'student_id':'INTEGER','feature_period':'INTEGER','case_id':'VARCHAR(40)','action':'VARCHAR(200)','dropout_intention':'VARCHAR(30)'}
            for column,data_type in additions.items():
                if column not in columns:connection.execute(text(f'ALTER TABLE interventions ADD COLUMN {column} {data_type}'))
app=FastAPI(title="NeuroClass",version="0.1.0",docs_url="/api/docs",openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware,allow_origins=ALLOWED_ORIGINS,allow_credentials=False,allow_methods=["GET","POST","DELETE"],allow_headers=["Authorization","Content-Type"])
@app.middleware('http')
async def security_headers(request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
    response.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control']='no-store'
    return response
frontend=ROOT/"Frontend"; app.mount("/static",StaticFiles(directory=frontend/"static"),name="static")
@app.get("/",include_in_schema=False)
def index(): return FileResponse(frontend/"index.html")
@app.get("/api/health")
def health(): return {"status":"ok"}
@app.post("/api/auth/login")
def login(data:Login,db:Session=Depends(get_db)):
    user=db.scalar(select(User).join(Institution,Institution.id==User.institution_id).where(User.email==data.email,User.active.is_(True),Institution.active.is_(True)))
    if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Credenciais inválidas")
    return {"access_token":issue_token(user.id,user.institution_id,user.role),"token_type":"bearer"}
@app.get("/api/auth/me")
def me(user:User=Depends(current_user)): return {"id":user.id,"email":user.email,"role":user.role,"institution_id":user.institution_id}
@app.get("/api/institution")
def institution(db:Session=Depends(get_db),user:User=Depends(current_user)):
    obj=db.scalar(select(Institution).where(Institution.id==user.institution_id))
    return {"id":obj.id,"name":obj.name} if obj else {"id":user.institution_id,"name":"Instituição"}
@app.get('/api/users')
def users(db:Session=Depends(get_db),user:User=Depends(roles('admin'))):
    rows=db.scalars(select(User).where(User.institution_id==user.institution_id).order_by(User.email)).all()
    return [{'id':row.id,'email':row.email,'role':row.role,'active':row.active} for row in rows]
@app.post('/api/users',status_code=201)
def add_user(data:UserIn,db:Session=Depends(get_db),user:User=Depends(roles('admin'))):
    if data.role not in {'admin','follow_up','read_only'}:raise HTTPException(422,'Papel inválido')
    if db.scalar(select(User).where(User.email==data.email)):raise HTTPException(409,'Usuário duplicado')
    obj=User(institution_id=user.institution_id,email=data.email,password_hash=hash_password(data.password),role=data.role);db.add(obj)
    try:db.commit();db.refresh(obj);return {'id':obj.id,'email':obj.email,'role':obj.role,'active':obj.active}
    except IntegrityError:db.rollback();raise HTTPException(409,'Usuário duplicado')
@app.get("/api/students")
def students(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(Student).where(Student.institution_id==user.institution_id)).all()
@app.post("/api/students",status_code=201)
def add_student(data:StudentIn,db:Session=Depends(get_db),user:User=Depends(roles("admin","follow_up"))):
    obj=Student(institution_id=user.institution_id,**data.model_dump()); db.add(obj)
    try: db.commit(); db.refresh(obj); return obj
    except IntegrityError: db.rollback(); raise HTTPException(409,"Estudante duplicado")
@app.get("/api/courses")
def courses(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(Course).where(Course.institution_id==user.institution_id)).all()
@app.post("/api/courses",status_code=201)
def add_course(data:CourseIn,db:Session=Depends(get_db),user:User=Depends(roles("admin"))):
    obj=Course(institution_id=user.institution_id,**data.model_dump()); db.add(obj)
    try: db.commit(); db.refresh(obj); return obj
    except IntegrityError: db.rollback(); raise HTTPException(409,"Oferta duplicada")
@app.get("/api/enrollments")
def enrollments(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(Enrollment).where(Enrollment.institution_id==user.institution_id)).all()
@app.get('/api/enrollments/{enrollment_id}')
def enrollment_detail(enrollment_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    enrollment=db.scalar(select(Enrollment).where(Enrollment.id==enrollment_id,Enrollment.institution_id==user.institution_id))
    if not enrollment:raise HTTPException(404,'Matrícula não encontrada')
    predictions=db.scalars(select(Prediction).where(Prediction.institution_id==user.institution_id,Prediction.enrollment_id==enrollment_id).order_by(Prediction.feature_period)).all(); interventions=db.scalars(select(Intervention).where(Intervention.institution_id==user.institution_id,Intervention.enrollment_id==enrollment_id).order_by(Intervention.created_at)).all()
    return {'enrollment':enrollment,'predictions':predictions,'interventions':interventions}
@app.post("/api/enrollments",status_code=201)
def add_enrollment(data:EnrollmentIn,db:Session=Depends(get_db),user:User=Depends(roles("admin"))):
    student=db.scalar(select(Student).where(Student.id==data.student_id,Student.institution_id==user.institution_id)); course=db.scalar(select(Course).where(Course.id==data.course_id,Course.institution_id==user.institution_id))
    if not student or not course: raise HTTPException(422,"Aluno ou oferta não pertence à instituição")
    obj=Enrollment(institution_id=user.institution_id,**data.model_dump()); db.add(obj)
    try: db.commit(); db.refresh(obj); return obj
    except IntegrityError: db.rollback(); raise HTTPException(409,"Matrícula duplicada")
@app.get("/api/periods")
def periods(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(Period).where(Period.institution_id==user.institution_id).order_by(Period.number)).all()
@app.get("/api/packages")
def packages(db:Session=Depends(get_db),user:User=Depends(current_user)):
    rows=db.scalars(select(InstitutionalPackage).where(InstitutionalPackage.institution_id==user.institution_id)).all()
    return [{'id':row.id,'version':row.version,'checksum':row.checksum,'active':row.active} for row in rows]
@app.post("/api/interventions",status_code=201)
def intervention(data:InterventionIn,db:Session=Depends(get_db),user:User=Depends(roles("admin","follow_up"))):
    enr=db.scalar(select(Enrollment).where(Enrollment.id==data.enrollment_id,Enrollment.institution_id==user.institution_id))
    if not enr: raise HTTPException(404,"Matrícula não encontrada")
    current_period=db.scalar(select(func.max(Prediction.feature_period)).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,ModelVersion.kind=='adaptive'))
    prediction=db.scalar(select(Prediction).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,Prediction.enrollment_id==enr.id,Prediction.feature_period==current_period,Prediction.predicted_class==1,ModelVersion.kind=='adaptive')) if current_period is not None else None
    if not prediction:raise HTTPException(409,'Atendimento disponível somente para indicação de evasão no período operacional mais recente')
    if db.scalar(select(Intervention.id).where(Intervention.institution_id==user.institution_id,Intervention.enrollment_id==enr.id,Intervention.feature_period==current_period)):raise HTTPException(409,'Esta matrícula já possui atendimento no período mais recente')
    obj=Intervention(institution_id=user.institution_id,student_id=enr.student_id,feature_period=current_period,created_by=user.id,**data.model_dump()); db.add(obj); db.commit(); db.refresh(obj); return obj
@app.post('/api/interventions/student',status_code=201)
def student_intervention(data:StudentInterventionIn,db:Session=Depends(get_db),user:User=Depends(roles('admin','follow_up'))):
    student=db.scalar(select(Student).where(Student.id==data.student_id,Student.institution_id==user.institution_id))
    if not student:raise HTTPException(404,'Estudante não encontrado')
    enrollments=db.scalars(select(Enrollment).where(Enrollment.institution_id==user.institution_id,Enrollment.student_id==student.id,Enrollment.id.in_(data.enrollment_ids))).all()
    if len(enrollments)!=len(data.enrollment_ids):raise HTTPException(422,'Uma ou mais matrículas não pertencem ao estudante e à instituição')
    eligible=set(db.scalars(select(Prediction.enrollment_id).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,Prediction.feature_period==data.feature_period,Prediction.enrollment_id.in_(data.enrollment_ids),Prediction.predicted_class==1,ModelVersion.kind=='adaptive')).all())
    if eligible!=set(data.enrollment_ids):raise HTTPException(422,'Selecione somente matrículas com indicação de evasão no período de referência')
    case_id=uuid4().hex
    objects=[Intervention(institution_id=user.institution_id,enrollment_id=enrollment_id,student_id=student.id,feature_period=data.feature_period,case_id=case_id,reason=data.reason,action=data.action,dropout_intention=data.dropout_intention,notes=data.notes,created_by=user.id) for enrollment_id in data.enrollment_ids]
    db.add_all(objects);db.add(AuditLog(institution_id=user.institution_id,user_id=user.id,action='student_intervention_created',entity='student',entity_id=str(student.id),details=f'case_id={case_id}; period={data.feature_period}; enrollments={sorted(data.enrollment_ids)}'))
    db.commit()
    return {'case_id':case_id,'student_id':student.id,'feature_period':data.feature_period,'enrollment_ids':data.enrollment_ids,'records':len(objects)}
@app.get("/api/predictions")
def predictions(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(Prediction).where(Prediction.institution_id==user.institution_id).order_by(Prediction.feature_period.desc())).all()
@app.get("/api/risk-monitoring")
def risk_monitoring(period:int|None=None,indicated:bool|None=True,db:Session=Depends(get_db),user:User=Depends(current_user)):
    if period is None: period=db.scalar(select(func.max(Prediction.feature_period)).where(Prediction.institution_id==user.institution_id))
    if period is None:return []
    query=select(Prediction,Enrollment,Student,Course,ModelVersion).join(Enrollment,Enrollment.id==Prediction.enrollment_id).join(Student,Student.id==Enrollment.student_id).join(Course,Course.id==Enrollment.course_id).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,Prediction.feature_period==period,ModelVersion.kind=='adaptive')
    if indicated is not None:query=query.where(Prediction.predicted_class==int(indicated))
    rows=db.execute(query.order_by(Prediction.score.desc())).all()
    counts=dict(db.execute(select(Intervention.enrollment_id,func.count(Intervention.id)).where(Intervention.institution_id==user.institution_id).group_by(Intervention.enrollment_id)).all())
    current_counts=dict(db.execute(select(Intervention.enrollment_id,func.count(Intervention.id)).where(Intervention.institution_id==user.institution_id,Intervention.feature_period==period).group_by(Intervention.enrollment_id)).all())
    previous={x[0] for x in db.execute(select(Prediction.enrollment_id).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,Prediction.feature_period==period-1,Prediction.predicted_class==1,ModelVersion.kind=='adaptive')).all()}
    latest_period=db.scalar(select(func.max(Prediction.feature_period)).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,ModelVersion.kind=='adaptive'))
    enrollment_ids={e.id for _,e,_,_,_ in rows}
    latest_by_enrollment=dict(db.execute(select(Prediction.enrollment_id,func.max(Prediction.feature_period)).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,Prediction.enrollment_id.in_(enrollment_ids),ModelVersion.kind=='adaptive').group_by(Prediction.enrollment_id)).all()) if enrollment_ids else {}
    available_outcomes={}
    if enrollment_ids and latest_period is not None:
        for outcome in db.scalars(select(Outcome).where(Outcome.institution_id==user.institution_id,Outcome.enrollment_id.in_(enrollment_ids),Outcome.observed_at_period.is_not(None),Outcome.observed_at_period<=latest_period).order_by(Outcome.observed_at_period)).all():available_outcomes[(outcome.enrollment_id,outcome.target_period)]=outcome
    result=[]
    for p,e,s,c,m in rows:
        outcome=available_outcomes.get((e.id,p.target_period));current_count=current_counts.get(e.id,0)
        if current_count:case_status='Atendido'
        elif outcome and outcome.value is not None:case_status='Encerrado'
        elif p.feature_period!=latest_period or latest_by_enrollment.get(e.id)!=p.feature_period or not p.predicted_class:case_status='Sem indicação atual'
        else:case_status='Pendente'
        observed_outcome='Evasão observada' if outcome and outcome.value==1 else 'Não evasão observada' if outcome and outcome.value==0 else 'Desfecho indefinido' if outcome else 'Ainda não disponível'
        result.append({"prediction_id":p.id,"enrollment_id":e.id,"student_db_id":s.id,"student_id":s.external_id,"student_name":s.display_name,"course":c.code,"presentation":c.presentation,"course_title":c.title,"feature_period":p.feature_period,"target_period":p.target_period,"score":p.score,"predicted_class":p.predicted_class,"classification":"Evasão prevista" if p.predicted_class else "Não evasão prevista","risk_band":p.risk_band,"model_version":m.version,"threshold":m.threshold,"recurrent":e.id in previous,"intervention_count":counts.get(e.id,0),"current_intervention_count":current_count,"status":"Acompanhamento registrado" if current_count else "Acompanhamento pendente","case_status":case_status,"observed_outcome":observed_outcome,"outcome_value":outcome.value if outcome else None,"outcome_observed_at_period":outcome.observed_at_period if outcome else None,"action_allowed":bool(p.predicted_class)})
    return result
@app.get('/api/student-monitoring')
def student_monitoring(period:int|None=None,include_without_indication:bool=False,db:Session=Depends(get_db),user:User=Depends(current_user)):
    rows=risk_monitoring(period,None,db,user)
    if not rows:return []
    selected_period=rows[0]['feature_period']
    student_ids={row['student_db_id'] for row in rows}
    enrollment_ids={row['enrollment_id'] for row in rows}
    interventions=db.execute(select(Intervention,Enrollment,Course).join(Enrollment,Enrollment.id==Intervention.enrollment_id).join(Course,Course.id==Enrollment.course_id).where(Intervention.institution_id==user.institution_id,Enrollment.student_id.in_(student_ids)).order_by(Intervention.created_at.desc())).all()
    history={student_id:[] for student_id in student_ids}
    for item,enrollment,course in interventions:
        history.setdefault(enrollment.student_id,[]).append({'id':item.id,'case_id':item.case_id or f'legacy-{item.id}','enrollment_id':enrollment.id,'course':course.code,'presentation':course.presentation,'feature_period':item.feature_period,'reason':item.reason,'action':item.action,'dropout_intention':item.dropout_intention,'notes':item.notes,'created_at':item.created_at})
    prediction_history={student_id:[] for student_id in student_ids}
    historical_rows=db.execute(select(Prediction,Enrollment,Course,ModelVersion).join(Enrollment,Enrollment.id==Prediction.enrollment_id).join(Course,Course.id==Enrollment.course_id).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,Enrollment.student_id.in_(student_ids),ModelVersion.kind=='adaptive').order_by(Prediction.feature_period,Course.code,Course.presentation)).all()
    for prediction,enrollment,course,model in historical_rows:
        prediction_history.setdefault(enrollment.student_id,[]).append({'enrollment_id':enrollment.id,'course':course.code,'presentation':course.presentation,'feature_period':prediction.feature_period,'target_period':prediction.target_period,'classification':'Evasão prevista' if prediction.predicted_class else 'Não evasão prevista','predicted_class':prediction.predicted_class,'score':prediction.score,'threshold':model.threshold,'model_version':model.version})
    grouped={}
    for row in rows:
        grouped.setdefault(row['student_db_id'],{'student_db_id':row['student_db_id'],'student_id':row['student_id'],'student_name':row['student_name'],'feature_period':selected_period,'target_period':row['target_period'],'enrollments':[],'prediction_history':prediction_history.get(row['student_db_id'],[])})['enrollments'].append(row)
    result=[]
    for student_id,item in grouped.items():
        positive=[row for row in item['enrollments'] if row['predicted_class']==1]
        if not positive and not include_without_indication:continue
        item['eligible_enrollments']=len(item['enrollments']);item['indicated_enrollments']=len(positive);item['max_positive_score']=max((row['score'] for row in positive),default=max(row['score'] for row in item['enrollments']))
        item['recurrent']=any(row['recurrent'] for row in positive);item['pending_enrollments']=sum(row['case_status']=='Pendente' for row in positive)
        item['status']='Acompanhamento pendente' if item['pending_enrollments'] else 'Acompanhamento registrado' if positive and any(row['case_status']=='Atendido' for row in positive) else 'Sem indicação atual';item['history']=history.get(student_id,[])
        result.append(item)
    return sorted(result,key=lambda item:(-item['max_positive_score'],str(item['student_id'])))
@app.get("/api/dashboard")
def dashboard(period:int|None=None,db:Session=Depends(get_db),user:User=Depends(current_user)):
    available=[x[0] for x in db.execute(select(Prediction.feature_period).join(ModelVersion,ModelVersion.id==Prediction.model_version_id).where(Prediction.institution_id==user.institution_id,ModelVersion.kind=='adaptive').distinct().order_by(Prediction.feature_period)).all()]
    latest=max(available) if available else None
    selected=period if period in available else latest
    risk=risk_monitoring(selected,None,db,user) if selected is not None else []
    batches=db.scalars(select(ImportBatch).where(ImportBatch.institution_id==user.institution_id).order_by(ImportBatch.created_at.desc())).all()
    current_ids={x['enrollment_id'] for x in risk};current_interventions=db.scalar(select(func.count(Intervention.id)).where(Intervention.institution_id==user.institution_id,Intervention.enrollment_id.in_(current_ids),Intervention.feature_period==selected)) if current_ids else 0
    offers=[]
    for course,presentation in sorted({(x['course'],x['presentation']) for x in risk}):
        rows=[x for x in risk if x['course']==course and x['presentation']==presentation];positive=sum(x['predicted_class']==1 for x in rows)
        offers.append({"course":course,"presentation":presentation,"enrollments":len(rows),"indicated":positive,"not_indicated":len(rows)-positive,"indicated_percentage":positive/len(rows) if rows else 0})
    offers.sort(key=lambda x:(-x['indicated_percentage'],-x['indicated'],x['course'],x['presentation']))
    return {"period":selected,"available_periods":available,"enrollments":len(risk),"students":len({x['student_id'] for x in risk}),"courses":len(offers),"indicated":sum(x['predicted_class']==1 for x in risk),"indicated_students":len({x['student_id'] for x in risk if x['predicted_class']==1}),"not_indicated":sum(x['predicted_class']==0 for x in risk),"offers":offers,"offers_total_validated":sum(x['enrollments'] for x in offers)==len(risk),"interventions":current_interventions or 0,"latest_import":({"period_number":batches[0].period_number,"revision":batches[0].revision,"rows":batches[0].rows,"state":batches[0].state,"created_at":batches[0].created_at} if batches else None)}
@app.get("/api/ai-status")
def ai_status(db:Session=Depends(get_db),user:User=Depends(current_user)):
    package=db.scalar(select(InstitutionalPackage).where(InstitutionalPackage.institution_id==user.institution_id,InstitutionalPackage.active.is_(True)).order_by(InstitutionalPackage.id.desc()))
    versions=db.scalars(select(ModelVersion).where(ModelVersion.institution_id==user.institution_id,ModelVersion.current.is_(True),ModelVersion.kind=='adaptive')).all()
    cycle=db.scalar(select(CycleRun).where(CycleRun.institution_id==user.institution_id).order_by(CycleRun.period_number.desc()))
    evaluation=db.scalar(select(Evaluation).where(Evaluation.institution_id==user.institution_id).order_by(Evaluation.period_number.desc()))
    latest_import=db.scalar(select(func.max(ImportBatch.period_number)).where(ImportBatch.institution_id==user.institution_id,ImportBatch.state=='completed'))
    retraining=db.scalar(select(CycleRun).where(CycleRun.institution_id==user.institution_id,CycleRun.period_number>=3).order_by(CycleRun.period_number.desc()))
    return {"package":package.version if package else None,"models":[{"kind":m.kind,"version":m.version,"trained_through_period":m.trained_through_period} for m in versions],"last_cycle":({"period":cycle.period_number,"state":cycle.state,"decision":cycle.decision,"completed_at":cycle.completed_at} if cycle else None),"last_retraining":({"period":retraining.period_number,"decision":retraining.decision,"completed_at":retraining.completed_at} if retraining else None),"last_evaluation":({"period":evaluation.period_number,"model_kind":evaluation.model_kind} if evaluation else None),"next_expected_period":min(29,(latest_import or 0)+1)}
@app.get("/api/evaluations")
def evaluations(db:Session=Depends(get_db),user:User=Depends(current_user)):
    import json
    rows=db.scalars(select(Evaluation).where(Evaluation.institution_id==user.institution_id,Evaluation.model_kind=='adaptive').order_by(Evaluation.period_number)).all();result=[]
    for row in rows:
        metrics=json.loads(row.metrics_json);cycle=db.scalar(select(CycleRun).where(CycleRun.institution_id==user.institution_id,CycleRun.period_number==row.period_number+1));version=db.scalar(select(ModelVersion.version).join(Prediction,Prediction.model_version_id==ModelVersion.id).where(Prediction.institution_id==user.institution_id,Prediction.feature_period==row.period_number,ModelVersion.kind=='adaptive').limit(1))
        for scope,values in (("Prospectiva temporal operacional (todos os elegíveis)",metrics),("Prospectiva independente (estudantes da partição de teste)",metrics.get('independent_test'))):
            if values:result.append({"period_number":row.period_number,"model_version":version,"population":values.get('n'),"accuracy":values.get('accuracy'),"precision":values.get('precision'),"recall":values.get('recall'),"f1":values.get('f1'),"loss":values.get('binary_cross_entropy'),"tn":values.get('tn'),"fp":values.get('fp'),"fn":values.get('fn'),"tp":values.get('tp'),"update_decision":cycle.decision if cycle else None,"evaluation_type":scope})
    return result
@app.get("/api/imports")
def imports(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(ImportBatch).where(ImportBatch.institution_id==user.institution_id).order_by(ImportBatch.period_number)).all()
@app.post("/api/imports",status_code=201)
async def import_period(period_number:int=Form(...),revision:int=Form(1),file:UploadFile=File(...),db:Session=Depends(get_db),user:User=Depends(roles("admin"))):
    if not file.filename.lower().endswith('.csv'): raise HTTPException(415,"Somente CSV")
    from .core.config import MAX_UPLOAD_MB
    content=await file.read((MAX_UPLOAD_MB+1)*1024*1024)
    if len(content)>MAX_UPLOAD_MB*1024*1024: raise HTTPException(413,"Arquivo excede o limite")
    try: return process_csv(db,user,period_number,revision,content)
    except ValueError as exc: db.rollback(); raise HTTPException(422,str(exc))
@app.get('/api/cycles')
def cycles(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(CycleRun).where(CycleRun.institution_id==user.institution_id).order_by(CycleRun.period_number)).all()
@app.get('/api/interventions')
def interventions(db:Session=Depends(get_db),user:User=Depends(current_user)): return db.scalars(select(Intervention).where(Intervention.institution_id==user.institution_id).order_by(Intervention.created_at.desc())).all()
@app.get('/api/export/predictions.csv')
def export_predictions(db:Session=Depends(get_db),user:User=Depends(roles('admin','follow_up'))):
    import csv,io
    rows=db.scalars(select(Prediction).where(Prediction.institution_id==user.institution_id).order_by(Prediction.feature_period,Prediction.enrollment_id)).all();out=io.StringIO();writer=csv.writer(out);writer.writerow(['enrollment_id','feature_period','target_period','score','predicted_class','risk_band','model_version_id'])
    for x in rows:writer.writerow([x.enrollment_id,x.feature_period,x.target_period,x.score,x.predicted_class,x.risk_band,x.model_version_id])
    db.add(AuditLog(institution_id=user.institution_id,user_id=user.id,action='predictions_exported',entity='prediction',details=f'rows={len(rows)}'));db.commit();return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=predictions.csv'})
@app.delete('/api/students/{student_id}',status_code=204)
def delete_student(student_id:int,db:Session=Depends(get_db),user:User=Depends(roles('admin'))):
    student=db.scalar(select(Student).where(Student.id==student_id,Student.institution_id==user.institution_id))
    if not student:raise HTTPException(404,'Estudante não encontrado')
    enrollments=db.scalars(select(Enrollment).where(Enrollment.student_id==student.id,Enrollment.institution_id==user.institution_id)).all()
    for enrollment in enrollments:
        db.query(Prediction).filter_by(institution_id=user.institution_id,enrollment_id=enrollment.id).delete();db.query(Outcome).filter_by(institution_id=user.institution_id,enrollment_id=enrollment.id).delete();db.query(Intervention).filter_by(institution_id=user.institution_id,enrollment_id=enrollment.id).delete();db.query(AcademicRecord).filter_by(institution_id=user.institution_id,enrollment_id=enrollment.id).delete();db.delete(enrollment)
    db.delete(student);db.add(AuditLog(institution_id=user.institution_id,user_id=user.id,action='student_deleted',entity='student',entity_id=str(student_id),details='Exclusão autorizada com dependências'));db.commit()

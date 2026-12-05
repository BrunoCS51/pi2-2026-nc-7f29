from __future__ import annotations
import hashlib,json,shutil
from pathlib import Path
import numpy as np
import pandas as pd
from ..motor import MLP

class PackageError(ValueError): pass
def sha256(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
class InstitutionalPackage:
    def __init__(self,path):
        self.path=Path(path); self.manifest=json.loads((self.path/'manifest.json').read_text(encoding='utf-8'))
        for rel,digest in self.manifest['artifacts'].items():
            if sha256(self.path/rel)!=digest: raise PackageError(f'Hash divergente: {rel}')
        self.features=self.manifest['features']; self.normalizer=json.loads((self.path/'normalizer.json').read_text(encoding='utf-8'))
        self.model=MLP(self.manifest['architecture']); self.model.load_npz(self.path/'model.npz')
    def matrix(self,frame,validate_keys=True):
        if any(c not in frame for c in self.features): raise PackageError('Colunas obrigatórias ausentes')
        if validate_keys and frame[self.manifest['keys']].duplicated().any(): raise PackageError('Chave de matrícula duplicada')
        out=np.empty((len(frame),len(self.features)))
        for i,c in enumerate(self.features):
            v=pd.to_numeric(frame[c],errors='coerce').to_numpy(float); lo,hi=self.normalizer['bounds'][c]; v=np.where(np.isnan(v),lo,v); out[:,i]=0 if hi==lo else np.clip((v-lo)/(hi-lo),0,1)
        return out
    def predict(self,frame):
        score=self.model.predict_proba(self.matrix(frame)); q=self.manifest['risk_bands']; bands=np.where(score<q['q30'],'baixo',np.where(score<q['q70'],'medio','alto'))
        return pd.DataFrame({'score':score,'predicted_class':(score>=self.manifest['threshold']).astype(int),'risk_band':bands})

def install_oulad(source:Path,destination:Path):
    source=Path(source); destination=Path(destination); destination.mkdir(parents=True,exist_ok=True)
    config=json.loads((source/'config.json').read_text(encoding='utf-8')); model_meta=json.loads((source/'Modelos_Salvos/estatico/versao_001/modelo.json').read_text(encoding='utf-8')); normalizer=source/'Modelos_Salvos/normalizador_inicial.json'; model=source/'Modelos_Salvos/estatico/versao_001/modelo.npz'
    shutil.copy2(normalizer,destination/'normalizer.json'); shutil.copy2(model,destination/'model.npz')
    m=model_meta['metadata']; manifest={'package_version':'oulad-2026.12.03','source_experiment':'exp_20261203T150110828457Z_bce0_cabb2c96be62','schema_version':'oulad_mlp_candidates_v1','keys':['id_student','code_module_code','code_presentation_code'],'semantic_enrollment_key':['id_student','code_module','code_presentation'],'control_mappings':{'code_module_code':{'0':'AAA','1':'BBB','2':'CCC','3':'DDD','4':'EEE','5':'FFF','6':'GGG'},'code_presentation_code':{'0':'2013B','1':'2013J','2':'2014B','3':'2014J'}},'period_column':'periodo_global','target':'evadiu_proximo_periodo','label_delay_periods':1,'features':m['selected_features'],'architecture':m['architecture'],'threshold':m['threshold'],'risk_bands':m['risk_bands'],'training_policy':config['model'],'promotion_policy':config['retraining'],'limitations':['Score não calibrado','Publicação temporal das notas não existe no OULAD','Recall adaptativo observado inferior ao estático na simulação de referência'],'artifacts':{'normalizer.json':sha256(destination/'normalizer.json'),'model.npz':sha256(destination/'model.npz')}}
    (destination/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8'); return manifest

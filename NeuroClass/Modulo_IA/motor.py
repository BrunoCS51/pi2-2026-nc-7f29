from __future__ import annotations
import numpy as np
from dataclasses import dataclass

@dataclass
class TrainingResult:
    history:list[dict]; best_epoch:int; best_validation_loss:float; epochs_run:int; stop_reason:str

class MLP:
    def __init__(self,sizes,seed=42):
        self.sizes=list(sizes); r=np.random.default_rng(seed); self.weights=[]; self.biases=[]
        for a,b in zip(sizes[:-1],sizes[1:]):
            limit=np.sqrt(6/(a+b)); self.weights.append(r.uniform(-limit,limit,(a,b))); self.biases.append(np.zeros((1,b)))
    @staticmethod
    def sigmoid(x):
        x=np.asarray(x,float); out=np.empty_like(x); pos=x>=0; out[pos]=1/(1+np.exp(-x[pos])); z=np.exp(x[~pos]); out[~pos]=z/(1+z); return out
    def forward(self,x,cache=False):
        acts=[np.asarray(x,float)]; raws=[]
        for i,(w,b) in enumerate(zip(self.weights,self.biases)):
            z=acts[-1]@w+b; raws.append(z); acts.append(self.sigmoid(z) if i==len(self.weights)-1 else np.tanh(z))
        return (acts[-1],acts,raws) if cache else acts[-1]
    def predict_proba(self,x): return self.forward(x).reshape(-1)
    def loss(self,x,y):
        p=np.clip(self.predict_proba(x),1e-12,1-1e-12); y=np.asarray(y).reshape(-1); return float(np.mean(-(y*np.log(p)+(1-y)*np.log(1-p))))
    def gradients(self,x,y):
        p,a,z=self.forward(x,True); d=p-np.asarray(y,float).reshape(-1,1); n=max(1,len(x)); gw=[None]*len(self.weights); gb=[None]*len(self.weights)
        for i in range(len(self.weights)-1,-1,-1):
            gw[i]=a[i].T@d/n; gb[i]=d.sum(0,keepdims=True)/n
            if i:d=(d@self.weights[i].T)*(1-a[i]**2)
        return gw,gb
    def state(self): return {'weights':[x.copy() for x in self.weights],'biases':[x.copy() for x in self.biases]}
    def set_state(self,state): self.weights=[np.asarray(x,float).copy() for x in state['weights']];self.biases=[np.asarray(x,float).copy() for x in state['biases']]
    def fit(self,x,y,xv,yv,learning_rate=.001,momentum=0,batch_size=4,max_epochs=1000,validation_loss_target=1e-7,patience=100,min_delta=0,seed=42):
        if not len(x) or not len(xv): raise ValueError('Treino e validação não podem estar vazios')
        rng=np.random.default_rng(seed); vw=[np.zeros_like(w) for w in self.weights];vb=[np.zeros_like(b) for b in self.biases];best=self.state();best_loss=float('inf');best_epoch=0;stale=0;history=[];reason='maximum_epochs'
        for epoch in range(1,max_epochs+1):
            order=rng.permutation(len(x))
            for start in range(0,len(order),batch_size):
                idx=order[start:start+batch_size];gw,gb=self.gradients(x[idx],np.asarray(y)[idx])
                for i in range(len(self.weights)):
                    vw[i]=momentum*vw[i]-learning_rate*gw[i];vb[i]=momentum*vb[i]-learning_rate*gb[i];self.weights[i]+=vw[i];self.biases[i]+=vb[i]
            tl=self.loss(x,y);vl=self.loss(xv,yv);history.append({'epoch':epoch,'training_loss':tl,'validation_loss':vl})
            if vl<best_loss-min_delta:best_loss=vl;best_epoch=epoch;best=self.state();stale=0
            else:stale+=1
            if vl<=validation_loss_target:reason='validation_loss_target';break
            if stale>=patience:reason='patience_exhausted';break
        self.set_state(best);return TrainingResult(history,best_epoch,best_loss,len(history),reason)
    def load_npz(self,path):
        data=np.load(path); self.weights=[np.asarray(data[f"weight_{i}"],float) for i in range(len(self.weights))]; self.biases=[np.asarray(data[f"bias_{i}"],float) for i in range(len(self.biases))]

    def save_npz(self,path):
        arrays={};
        for i,v in enumerate(self.weights):arrays[f'weight_{i}']=v
        for i,v in enumerate(self.biases):arrays[f'bias_{i}']=v
        np.savez_compressed(path,**arrays)

def classification_metrics(y,scores,threshold):
    y=np.asarray(y,int); s=np.asarray(scores,float); p=(s>=threshold).astype(int); tp=int(((y==1)&(p==1)).sum());tn=int(((y==0)&(p==0)).sum());fp=int(((y==0)&(p==1)).sum());fn=int(((y==1)&(p==0)).sum()); div=lambda a,b:a/b if b else None
    clip=np.clip(s,1e-12,1-1e-12); bce=float(np.mean(-(y*np.log(clip)+(1-y)*np.log(1-clip)))) if len(y) else None
    return {"n":len(y),"tn":tn,"fp":fp,"fn":fn,"tp":tp,"accuracy":div(tp+tn,len(y)),"precision":div(tp,tp+fp),"recall":div(tp,tp+fn),"specificity":div(tn,tn+fp),"f1":div(2*tp,2*tp+fp+fn),"binary_cross_entropy":bce,"positives":int((y==1).sum()),"negatives":int((y==0).sum())}

def select_threshold(y,scores):
    best=(float('-inf'),.5)
    for t in np.unique(np.r_[0,np.asarray(scores),1]):
        value=classification_metrics(y,scores,float(t))['f1']; value=-1 if value is None else value
        if value>best[0]:best=(value,float(t))
    return best[1]

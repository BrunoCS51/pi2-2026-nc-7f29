from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
class Login(BaseModel): email:str; password:str
class StudentIn(BaseModel): external_id:str=Field(min_length=1,max_length=100); display_name:str|None=None
class CourseIn(BaseModel): code:str; presentation:str; title:str|None=None
class EnrollmentIn(BaseModel): student_id:int; course_id:int
class InterventionIn(BaseModel): enrollment_id:int; reason:str=Field(min_length=3,max_length=200); dropout_intention:Literal['Sim','Não','Não foi possível identificar']; notes:str|None=None
class StudentInterventionIn(BaseModel):
    student_id:int
    enrollment_ids:list[int]=Field(min_length=1)
    feature_period:int=Field(ge=1,le=29)
    reason:str=Field(min_length=3,max_length=200)
    action:str=Field(min_length=3,max_length=200)
    dropout_intention:Literal['Sim','Não','Não foi possível identificar']
    notes:str|None=Field(default=None,max_length=1000)
    @field_validator('enrollment_ids')
    @classmethod
    def unique_enrollments(cls,value):
        if len(value)!=len(set(value)):raise ValueError('Matrículas duplicadas no atendimento')
        return value
class UserIn(BaseModel): email:str; password:str=Field(min_length=10); role:str
class Out(BaseModel): model_config=ConfigDict(from_attributes=True)

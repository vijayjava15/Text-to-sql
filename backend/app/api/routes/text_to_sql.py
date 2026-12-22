import logging
from fastapi import APIRouter, Depends



@router.get('/getQuery', response_model=str)
def get_query()
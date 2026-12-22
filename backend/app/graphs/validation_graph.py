import logging
import operator
import re
from typing import Annotated, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph

from app.llm.schema_formatter import table_names, table_summary
from app.schemas.db_metadata import DatabaseMetadata
from app.schemas.query import RelevanceResult

logger = logging.getLogger(__name__)

MAX_LEN = 500
WRITE_WORDS = re.compile(
    r"\b(delete|drop|update|insert|truncate|alter|create|grant|revoke)\b", re.IGNORECASE
)

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are the gatekeeper of a read-only SQL analytics assistant for an e-commerce "
     "database. Decide if the user's question can be answered with a SELECT over these tables:\n"
     "{tables}\n\n"
     "Rules:\n"
     "- relevant=false for general knowledge, chit-chat, coding help, or data not in these tables.\n"
     "- relevant=false for any request to change data.\n"
     "- If relevant, list only the exact table names needed.\n"
     "- If ambiguous (e.g. 'best selling' = units or revenue), pick the most common meaning "
     "and state it in 'assumption'."),
    ("human", "{question}"),
])


class ValidationState(TypedDict, total=false):
    question:str
    reason:str
    tables:list[str]
    blocked_by: Literal["rules", "llm", "tables"] | None
    error: str | None



def build_validation_graph(llm:BaseChatModel, metadata:DatabaseMetadata)-> ValidationState : 
    chain = PROMPT | llm.with_structured_output(RelevanceResult)
    summary = table_summary(metadata)
    known = table_names(metadata)


    def rule_check(state:ValidationState) ->  ValidationState:
        q = state['question'].strip
        reason = None
        if not q:
            reason = 'question is empty'

        elif len(q) > MAX_LEN:
            reason = 'question length is too big'

        elif WRITE_WORDS.search(q):
            reason='question contains ddl queries ' 

        if reason:
           return {'reason':reason, 'tables':[], 'blocked_by':'rules'}            

        return {'question' : q}      


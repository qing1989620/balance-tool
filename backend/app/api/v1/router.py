"""v1 路由汇总。"""

from __future__ import annotations

from fastapi import APIRouter
from app.api.v1 import reader, forum, projects

from app.api.v1 import (admin, analysis, audit, auth, credit, decision, econ, employer,
                        materials, me, ocr, ops, qa, refund, reports, studio, system)

api_router = APIRouter()
api_router.include_router(reader.router)
api_router.include_router(forum.router)
api_router.include_router(system.router)
api_router.include_router(admin.router)
api_router.include_router(ops.router)
api_router.include_router(studio.router)
api_router.include_router(projects.router)
api_router.include_router(projects.public)
api_router.include_router(audit.router)
api_router.include_router(credit.router)
api_router.include_router(refund.router)
api_router.include_router(decision.router)
api_router.include_router(qa.router)
api_router.include_router(analysis.router)
api_router.include_router(econ.router)
api_router.include_router(auth.router)
api_router.include_router(me.router)
api_router.include_router(employer.router)
api_router.include_router(ocr.router)
api_router.include_router(materials.router)
api_router.include_router(reports.router)

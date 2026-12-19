import time
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from typing import List, Dict, Any, Set
from auth import get_api_key
from model_loader import ensure_models_config_fresh, get_express_models
from runtime_state import app_state
import model_capabilities as mc

router = APIRouter()
MODELS_REFRESH_TTL_SECONDS = 60.0


@router.get("/v1/models")
async def list_models(fastapi_request: Request, api_key: str = Depends(get_api_key)):
    current_time = time.time()
    refreshed = await ensure_models_config_fresh(max_age_seconds=MODELS_REFRESH_TTL_SECONDS)

    express_key_manager_instance = fastapi_request.app.state.express_key_manager

    has_web_proxy = app_state.is_web_proxy_enabled()
    has_express_key = express_key_manager_instance.get_total_keys() > 0

    raw_models = await get_express_models() if (has_express_key or has_web_proxy) else []

    final_model_list: List[Dict[str, Any]] = []
    processed_ids: Set[str] = set()

    def add_model(base_id: str):
        suffixes = [""]
        if "gemini" in base_id.lower() and mc.get_profile(base_id).get("supports_search", True):
            suffixes.append("-search")

        for suffix in suffixes:
            final_id = f"{base_id}{suffix}"
            if final_id in processed_ids:
                continue
            final_model_list.append({
                "id": final_id,
                "object": "model",
                "created": int(current_time),
                "owned_by": "google",
                "permission": [],
                "root": base_id,
                "parent": None,
            })
            processed_ids.add(final_id)

    for model_id in raw_models:
        add_model(model_id)

    if not (has_express_key or has_web_proxy):
        print("⚠️ [模型列表] 已收到 /v1/models 请求，但当前既未配置可用 Express API Key 也未开启 Cookie 直连，返回空列表。")
    else:
        source_note = "已检查并同步最新配置" if refreshed else f"沿用 {int(MODELS_REFRESH_TTL_SECONDS)}s 内已同步缓存"
        print(
            f"📋 [模型列表] 已响应 /v1/models（{source_note}）："
            f"共 {len(final_model_list)} 个模型（{len(raw_models)} 个基础模型）。"
        )

    return JSONResponse(
        content={"object": "list", "data": sorted(final_model_list, key=lambda item: item["id"])},
        headers={"Cache-Control": "no-store"},
    )

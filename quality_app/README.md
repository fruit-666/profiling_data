# 数据治理智能体 Web 应用

该应用将现有数据治理原型拆分为：

- `quality_app.api`：FastAPI 接口与页面入口。
- `ydata_profiling.quality`：五维数据质量分析领域层。
- `examples/htmls/数据治理智能体_用户体验优化版.html`：保持原型视觉与交互的前端。

## 启动

在 WSL 中执行：

```bash
source ~/miniconda3/etc/profile.d/conda.sh
conda activate ydata-profile
cd /mnt/d/programs/chaojigeti/data_quality/ydata-profiling-master/ydata-profiling-master
python -m pip install -r requirements-web.txt
PYTHONPATH=src:. uvicorn quality_app.api:app --host 0.0.0.0 --port 8765 --reload
```

打开 <http://127.0.0.1:8765>。接口文档位于 <http://127.0.0.1:8765/docs>。

## 当前 API

- `GET /api/health`：服务健康检查。
- `POST /api/analyze`：接收表头、二维行数据和质量规则，返回问题、五维评分与汇总指标。

前端保留 CSV 本地读取以便即时预览，但质量判断与评分由后端完成。

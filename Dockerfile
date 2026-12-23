# The hosted form (mcp.siliconwat.com). The pinned text is downloaded and checked against PINNED.json at BUILD time, so a
# running server needs no download and a wrong byte fails the build.
FROM python:3.13-slim
WORKDIR /app
COPY khmer_tipitaka_mcp ./khmer_tipitaka_mcp
COPY legal ./legal
COPY site ./site
ENV KHMER_TIPITAKA_CACHE=/app/text KHMER_TIPITAKA_INDEX=/app/index.pkl PYTHONUNBUFFERED=1
RUN python -c "from khmer_tipitaka_mcp import server as S; S.data_dir(); r=S.t_control({}); print(r); assert r.startswith('OK')" \
 && python -m khmer_tipitaka_mcp.http --index
USER nobody
CMD ["python", "-m", "khmer_tipitaka_mcp.http"]

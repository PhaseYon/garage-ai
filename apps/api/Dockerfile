FROM ghcr.io/astral-sh/uv:0.13 AS uv

FROM public.ecr.aws/lambda/python:3.14
COPY --from=uv /uv /bin/uv
COPY pyproject.toml uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project --quiet --output-file /tmp/requirements.txt \
    && uv pip install --no-cache --compile-bytecode --target . --requirements /tmp/requirements.txt
COPY src/garage_ebay garage_ebay
RUN python -m compileall -q garage_ebay
CMD ["garage_ebay.lambdas.api.handler"]

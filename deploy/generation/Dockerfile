FROM ghcr.io/ggml-org/llama.cpp@sha256:78a923e719db95803ffc5d1ab7f2c34e75eaebf12aad0d22e4eeb2ecc6d1c97c AS engine
FROM cgr.dev/chainguard/wolfi-base@sha256:046a67617955321254c25dcffa15f1e0d237249e244286edebf0e3a4ea526a22
RUN apk add --no-cache libstdc++ libgcc libgomp libssl3 libcrypto3 zlib zstd
WORKDIR /app
COPY --from=engine /app/llama-server /app/lib*.so* ./
ADD --checksum=sha256:6eb923e7d26e9cea28811e1a8e852009b21242fb157b26149d3b188f3a8c8653 --chmod=444 https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/41ba88dbac95fed2528c92514c131d73eb5a174b/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf /app/model.gguf
ENV LD_LIBRARY_PATH=/app
USER 10001:10001
EXPOSE 10000
CMD ["sh","-ec","test \"${#LLAMA_API_KEY}\" -ge 40 && exec ./llama-server -m /app/model.gguf -a aiops-qwen --host 0.0.0.0 --port 10000 --no-webui --no-slots --no-context-shift --no-warmup --log-disable -t 1 -tb 1 -np 1 -c 768 -b 128 -ub 64 -n 96"]

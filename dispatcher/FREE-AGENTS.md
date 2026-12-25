# Legion QA with free models

The cloud and local checks are independent. Both use the same four C++ functions in the Legion ports. Neither runs model-generated code, edits the game, pushes results to a branch or starts a long-running worker.

## OpenCode

The owner can change only `dispatcher/free_request.json` on `feature/legion-free-agents` to request a batch. Change the request number and set width from 1 to 15. The number just makes a new commit possible. Manual dispatch is supported once the workflow is on the default branch. The workflow has its own queue and read-only repository access. There is no timer, PR trigger or Go fallback.

A width above one starts with one DeepSeek Free probe. Only a verified zero-cost answer permits the batch. The probe is excluded from concurrency. The first nine slots use distinct models. Slots 10 through 15 reuse six of them. The CLI has a fresh profile, no account key, provider policies restricted to `opencode`, and no tool access. It only receives plain-language rules and shuffled synthetic inputs. The CLI binary is pinned and each free model must still have zero input and output prices in the public catalog.

Each session predicts eight outputs. The runner compares them with compiled C++, checks CLI cost and the session database provider and model. The step peak can include waiting. The text peak measures the intersection of client text intervals for verified responses. Neither metric measures GPU occupancy. With a single-session failure, especially HTTP 429, the batch is skipped and capacity is unknown. Respect the longest reported retry delay.

## Local Linux CPU run

Tested with the [Qwen2.5 Coder 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF/tree/f86cb2c1fa58255f8052cc32aeede1b7482d4361) Q4_K_M file and [llama.cpp b13708](https://github.com/ggml-org/llama.cpp/releases/tag/b13708). The model SHA-256 is `cc324af070c2ecbfd324a30884d2f951a7ff756aba85cb811a6ec436933bb046`. Keep the model and reports outside the checkout. Provide the file path in `MODEL` and run the server on loopback only.

```bash
llama-server -m "$MODEL" -ngl 0 -np 15 -c 15360 -t 7 -tb 8 -b 4096 -ub 1024 \
  --host 127.0.0.1 --port 19375 --alias legion-qa --no-webui --no-warmup
```

With the server running, use a second terminal at the repository root.

```bash
work=$(mktemp -d)
g++ -std=c++17 -Wall -Wextra -Werror dispatcher/free_oracle.cpp -o "$work/oracle"
for seed in 223 224; do
  python3 dispatcher/local_free_qa.py --oracle "$work/oracle" --seed "$seed" \
    --report "$work/qa-$seed.json"
done
python3 -m unittest discover -s dispatcher -p test_free_agents.py -v
```

Each worker generates integer test data under fixed input constraints. The C++ program validates the requested output. A failed worker receives the observed output and can try once more. The grammar fixes the given arguments and the output format. The model fills in the missing digits. Each task counts at most once. The local peak measures overlap from the first to last non-empty text fragment per response using a monotonic clock. The verified peak only counts answers that passed validation. One shared CPU model serves every worker. Local runs do not contact OpenCode.

## Recorded measurements

The Linux test environment reported nine logical processors. `free_qa_samples.json` contains inputs, observed outputs and stream intervals in nanoseconds relative to the first content in each batch. The regression test recomputes overlaps and replays all inputs against the C++ ports. Seeds 221 and 222 used an earlier prompt without examples and allowed changes to fixed digits. Seeds 223 and 224 use the current prompt with examples and enforce fixed digits in the grammar. Each pair used the same llama.cpp process with a fresh start for the first batch and an already loaded prompt cache for the second.

| Seed | Streams at peak | Verified streams at peak | Passed first attempt | Passed within two attempts | Wall time |
| --- | --- | --- | --- | --- | --- |
| 221 | 15 | 5 | 5 | 8 | 61.58 s |
| 222 | 15 | 6 | 6 | 8 | 26.58 s |
| 223 | 15 | 10 | 10 | 11 | 58.25 s |
| 224 | 15 | 10 | 10 | 11 | 23.28 s |

These short synthetic checks exercise test generation. They say little about sustained coding throughput, multi-file edits or a different host.

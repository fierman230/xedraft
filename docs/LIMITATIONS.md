# Known limitations

## 1. Chinese text decodes slower with the reduced draft vocabulary

The draft head scores IDs 0–98,303 and an aligned high-ID tail that retains control tokens. The middle range is masked. The lower acceptance on the tested Chinese prompts shows a limitation of this draft subset. Measured MTP draft acceptance from live traces:

| Prompt language | Stock (full draft vocabulary) | v1 (98,304 leading IDs plus tail) |
|---|---|---|
| English prose / code / JSON / lists / maths / SQL / dialogue | 0.55–0.88 | the same, or within ±4.5 points |
| German | 0.570 | 0.570 |
| Spanish | 0.696 | 0.696 |
| **Chinese** | **0.608** | **0.282** |

In an indicative speed check (n = 2 per language, not a qualified result), Chinese decoded at about 22–27 tok/s with v1 vs 28–40 tok/s with stock MTP. English, German and Spanish were 13–18 % faster with v1.

**Output is not affected**: the full model verifies every token. Only speed is.

**Workaround:** for Chinese, and probably Japanese and Korean (not measured), start with `-NoDraftVocab`. That keeps the kernel speedups and uses the full draft vocabulary.

## 2. One machine, one model

All results come from one Arc Pro B70 system and one model file ([COMPATIBILITY.md](COMPATIBILITY.md)). There's no independent reproduction on other hardware yet.

## 3. Binaries are not bit-reproducible

The patch series reproduces the intended source tree, and 1,586 comparable shader regions matched in the recorded builds. The full numerical qualification applies to the tested builds and paths. See [REPRODUCE.md](REPRODUCE.md) for binary differences and checks for your build.

## 4. The quality evaluation is private

The 158-item quality suite is private. The public tools can check short greedy outputs and speed. The archived full-logit result covers the 70-row panel described in [BENCHMARKS.md](BENCHMARKS.md#1-numerical-identity).

## 5. Energy figures are GPU-domain only

Energy per token comes from the GPU's power-domain counter, not the whole board, PC or wall socket. The −13.5 % is per generated token at the same power. It does not measure total system savings.

## 6. Speculative decoding varies by content

MTP speed depends on how predictable the text is. Typical in-use draft acceptance was about 0.83. Highly unpredictable text gains less. A reasoning budget other than 768 tokens wasn't graded for quality.

## 7. Single stream only

v1 was measured with one request at a time (`-np 1`). Throughput with parallel requests is unmeasured.

## 8. Experimental switches are present

Rejected experiments are still in the patch series (default off). One of them, split-K, **changes results**. Use only the six documented switches ([SWITCHES.md](SWITCHES.md)).

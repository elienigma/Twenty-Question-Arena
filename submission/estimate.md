# Cost and latency estimate

On 3 December 2026, I ran 20 scripted games using OpenAI's `gpt-6-luna`. Each game included 18 questions, one hint, and one final guess. The run recorded 380 model calls with zero failed calls or extra attempts. I estimated costs using USD $0.10 per million input tokens and $0.50 per million output tokens.

A move that used the model took **1.42 seconds on average** and **2.55 seconds at the 95th percentile**. This includes questions and hints. Players can expect a short wait after most questions, with occasional longer pauses. The slowest model move took 9.40 seconds. A full scripted game took 26.95 seconds on average, excluding time a real player would spend deciding what to ask.

The estimated average cost was **$0.000702 per game**. At the same rates and average token usage, **100 games would cost about $0.0702** and **1,000 games about $0.7018**. I calculated the average from the CSV token totals before rounding.

I would test a shorter host prompt that retains the secret, relevant facts, and allowed response format. It should reduce input token usage and may shorten the wait. I would rerun the same 20 games and check whether the average and 95th-percentile latency improve and whether reply validation still succeeds.

The main purpose of this repository is create a javascript interface to be used in ArgoCD UI, which can interact with the backend. The backend makes calls to AI Agents connected to OpenAI ( or other LLMs) to resolve issues faced with ArgoCD applications.

The backend suggests only Argocd APIs to the user to be run in the browser to get further information about the application and its resources to help the user.

There are other secondary purposes
1. have a record of number of input tokens supplied by the user, the number of output tokens produced by the LLM, the latency between uers input and output from LLM, and the cost incurred by the user.
2. Track if the user exceeds max_input_tokens, or LLM exceeds max_output_tokens and if the users exceeds the cost quota.
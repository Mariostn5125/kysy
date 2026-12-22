"""Optional model settings for comparison runs. Active only when KYSY_LLM_OPTS names a preset; the default path (temperature 0, thinking off) is untouched.
  card       the model card's non-thinking sampling
  think_low  thinking on at low effort, the model card's thinking sampling"""
import os, requests, ladder as L
PRESETS = {'default': dict(sampling=dict(temperature=0)),
           'card': dict(sampling=dict(temperature=0.7, top_p=0.8, top_k=20, presence_penalty=1.5)),
           'think_low': dict(sampling=dict(temperature=1.0, top_p=0.95, top_k=20), think='low', max_tokens=4000)}
O = PRESETS[os.environ['KYSY_LLM_OPTS']]
def llm_local(system, user, max_tokens=700):
    with L._lock: L.STATS['local_calls'] += 1
    body = dict(model='local', max_tokens=O.get('max_tokens', max_tokens), messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': user}], cache_prompt=True)
    body.update(O['sampling'])
    if O.get('think'): body['chat_template_kwargs'] = {'enable_thinking': True, 'reasoning_effort': O['think']}; body['reasoning_effort'] = O['think']
    else: body['chat_template_kwargs'] = {'enable_thinking': False}
    r = requests.post(L.LOCAL + '/v1/chat/completions', json=body, timeout=300); r.raise_for_status()
    return r.json()['choices'][0]['message'].get('content') or ''
L.llm_local = llm_local

"""Seed parsing and variation sequence follow RestoRenate 1.5."""
import json
import secrets

MAX_SEED=2**64-1
MAX_VARIANTS=100
VARIANT_COUNTS={str(n):n for n in range(1,MAX_VARIANTS+1)}

def variation_seeds(seed,count):
    if seed is None:
        return secrets.SystemRandom().sample(range(2**63-1),count)
    return [(seed+offset)%(MAX_SEED+1) for offset in range(count)]

def parse_seed(value):
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 20:
        value = int(value)
    return value if type(value) is int and 0 <= value <= MAX_SEED else None


def _json_object(raw):
    try:
        data=json.loads(raw)
    except (ValueError,TypeError,RecursionError):
        return {}
    return data if isinstance(data,dict) else {}


def _workflow_graph(workflow):
    """Use linked inputs before widgets. A connected widget often holds an old value."""
    graph={}
    links={}
    for link in workflow.get('links',[]) if isinstance(workflow.get('links'),list) else []:
        if isinstance(link,list) and len(link)>=3:
            links[str(link[0])]=[str(link[1]),link[2]]
        elif isinstance(link,dict) and 'id' in link and 'origin_id' in link:
            links[str(link['id'])]=[str(link['origin_id']),link.get('origin_slot',0)]
    nodes=workflow.get('nodes')
    for node in nodes if isinstance(nodes,list) else []:
        if not isinstance(node,dict) or not isinstance(node.get('type'),str) or node.get('mode') in (2,4):
            continue
        kind=node['type']
        inputs={}
        widgets=node.get('widgets_values')
        if isinstance(widgets,list) and widgets:
            if kind=='KSamplerAdvanced' and len(widgets)>1:
                inputs['noise_seed']=widgets[1]
            elif kind in ('RandomNoise','SamplerCustom'):
                inputs['noise_seed']=widgets[1 if kind=='SamplerCustom' and len(widgets)>1 else 0]
            elif kind in ('KSampler','Seed (rgthree)'):
                inputs['seed']=widgets[0]
            elif kind in ('CLIPTextEncode','smZ CLIPTextEncode'):
                inputs['text']=widgets[0]
            elif kind in ('PrimitiveNode','PrimitiveInt','PrimitiveString','PrimitiveStringMultiline'):
                inputs['value']=widgets[0]
            elif kind=='LoraLoaderModelOnly' and len(widgets)>=2:
                inputs.update(lora_name=widgets[0],strength_model=widgets[1])
            elif kind=='LoraLoader' and len(widgets)>=3:
                inputs.update(lora_name=widgets[0],strength_model=widgets[1],strength_clip=widgets[2])
            elif kind in ('CheckpointLoaderSimple','UNETLoader','UnetLoaderGGUF'):
                inputs['ckpt_name' if kind=='CheckpointLoaderSimple' else 'unet_name']=widgets[0]
            elif kind.startswith('Empty') and 'Latent' in kind and len(widgets)>1:
                inputs.update(width=widgets[0],height=widgets[1])
        ports=node.get('inputs')
        for port in ports if isinstance(ports,list) else []:
            if isinstance(port,dict) and isinstance(port.get('name'),str) and port.get('link') is not None:
                inputs[port['name']]=links.get(str(port['link']))
        graph[str(node.get('id'))]=(kind,inputs)
    return graph


def _comfy_values(graph):
    """Read data only. Trace the base pass, never run nodes or evaluate expressions."""
    def source(edge):
        if isinstance(edge,list) and len(edge)==2 and isinstance(edge[0],(int,str)):
            return str(edge[0])
        return None

    def upstream(start):
        pending=[start]
        seen=set()
        while pending:
            key=pending.pop()
            if key in seen or key not in graph:
                continue
            seen.add(key)
            pending.extend(source(edge) for edge in graph[key][1].values())
        return seen

    def value(edge,depth=0):
        if depth>32:
            return None
        if not isinstance(edge,list):
            return edge
        kind,inputs=graph.get(source(edge),('',{}))
        if kind=='Reroute' and len(inputs)==1:
            return value(next(iter(inputs.values())),depth+1)
        if kind in ('Seed (rgthree)','PrimitiveNode','PrimitiveInt','PrimitiveString',
                    'PrimitiveStringMultiline','INTConstant','String Literal','RandomNoise'):
            for k in ('seed','value','noise_seed','string'):
                if k in inputs:
                    return value(inputs[k],depth+1)
        return None

    def prompt_input(edge):
        # The published FLUX.3 and ERNIE workflows expand the user's input with
        # TextGenerateV2. Recover that input, never pretend it is the expanded text.
        kind, params = graph.get(source(edge), ('', {}))
        if kind != 'TextGenerateV2':
            return value(edge)
        prompt = params.get('prompt')
        # ERNIE inserts user text and dimensions into its authored template.
        for marker in ('{height}', '{width}', '{prompt}'):
            kind, fields = graph.get(source(prompt), ('', {}))
            if kind != 'StringReplace' or fields.get('find') != marker:
                break
            if marker == '{prompt}':
                return value(fields.get('replace'))
            prompt = fields.get('string')
        return value(params.get('prompt'))

    def text(edge):
        # Limit the total work even for cyclic or highly branched metadata.
        pending=[edge]
        parts=[]
        for _ in range(128):
            if not pending:
                return '\nBREAK\n'.join(parts)
            link=pending.pop()
            kind,inputs=graph.get(source(link),('',{}))
            if kind=='ConditioningZeroOut':
                return '' if not pending and not parts else None
            if kind=='ConditioningConcat':
                pending.extend([inputs.get('conditioning_from'),inputs.get('conditioning_to')])
            elif kind in ('CLIPTextEncode','smZ CLIPTextEncode','CLIPTextEncodeSDXL','CLIPTextEncodeFlux'):
                fields=[value(inputs[k]) for k in ('text','text_g','text_l','clip_l','t5xxl') if k in inputs]
                if 'text' in inputs:
                    fields=[prompt_input(inputs['text'])]
                if not fields or not all(isinstance(t,str) and t==fields[0] for t in fields):
                    return None
                parts.append(fields[0])
            elif 'conditioning' in inputs:
                pending.append(inputs['conditioning'])
            elif kind=='Reroute' and len(inputs)==1:
                pending.extend(inputs.values())
            else:
                return None
        return None

    samplers={key for key,(kind,_) in graph.items()
              if kind in ('KSampler','KSamplerAdvanced','SamplerCustom','SamplerCustomAdvanced')}
    if not samplers or len(samplers)>128:
        return {}
    outputs=[key for key,(kind,_) in graph.items() if kind=='SaveImage']
    if len(outputs)==1:
        samplers &= upstream(outputs[0])
    single_pass=len(samplers)==1
    rows=[]
    for key in samplers:
        kind,inputs=graph[key]
        latent=upstream(source(inputs.get('latent_image')))
        if latent & samplers:
            continue
        seed=value(inputs.get('seed' if kind=='KSampler' else 'noise' if kind=='SamplerCustomAdvanced' else 'noise_seed'))
        if kind=='SamplerCustomAdvanced':
            _,inputs=graph.get(source(inputs.get('guider')),('',{}))
        row={'seed':parse_seed(seed),'positive':text(inputs.get('positive',inputs.get('conditioning'))),
             'negative':text(inputs.get('negative'))}
        # Keep the seed for explicit import, but never offer the SeedVR2 upscaler as a checkpoint.
        restoration = any(graph[n][0]=='SeedVR2Conditioning' for n in upstream(source(inputs.get('positive'))))
        models=set() if restoration else upstream(source(inputs.get('model')))
        for n in models:
            node,params=graph[n]
            if (node=='LoraLoader' and params.get('lora_name')=='3DGlasses.safetensors'
                    and params.get('strength_model')==1 and params.get('strength_clip')==1):
                row['glasses']=True
        for name,ids in [('checkpoint',models),('size',latent)]:
            candidates=set()
            for node_id in ids:
                node,params=graph[node_id]
                if name=='checkpoint':
                    filename=value(params.get('ckpt_name',params.get('unet_name')))
                    if isinstance(filename,str):
                        candidates.add(filename.replace('\\','/').split('/')[-1])
                elif node.startswith('Empty') and 'Latent' in node:
                    size=tuple(value(params.get(k)) for k in ('width','height'))
                    if all(type(n) is int and 0<n<100000 for n in size):
                        candidates.add(size)
            if len(candidates)==1:
                row[name]=candidates.pop()
        if single_pass and len(outputs)==1 and 'size' in row:
            # Only a direct decoded text-to-image pass (possibly cropped for Z-Image).
            def child(node,port):
                return source(graph.get(node,('',{}))[1].get(port))
            decoder=child(outputs[0],'images')
            if graph.get(decoder,('',{}))[0]=='ImageCrop':
                crop=graph[decoder][1]
                dims=tuple(crop.get(k) for k in ('width','height'))
                if all(type(n) is int and n>0 for n in dims):
                    row['size']=dims
                decoder=child(decoder,'image')
            if (graph.get(decoder,('',{}))[0] in ('VAEDecode','VAEDecodeTiled')
                    and child(decoder,'samples')==key and not any(graph[n][0]=='LoadImage' for n in latent)):
                row['base']=True
                if any(graph[n][0]=='LoraLoader' and 'dmd' in str(graph[n][1].get('lora_name','')).lower() for n in models):
                    row['base_pass']='dmd'
                elif any(graph[n][0]=='LoraLoaderModelOnly' and graph[n][1].get('lora_name')=='LCM-LoRA-SD15.safetensors' for n in models):
                    row['base_pass']='lcm'
        rows.append(row)
    if not rows:
        return {}
    return {k:v for k,v in rows[0].items() if v is not None and all(row.get(k)==v for row in rows)}


def png_values(metadata):
    data=_json_object(metadata.get('prompt'))
    graph={key:(node['class_type'],node['inputs']) for key,node in data.items()
           if isinstance(node,dict) and isinstance(node.get('class_type'),str) and isinstance(node.get('inputs'),dict)}
    if not graph:
        graph=_workflow_graph(_json_object(metadata.get('workflow')))
    return _comfy_values(graph)


def seed_from_metadata(metadata):
    return png_values(metadata).get('seed')

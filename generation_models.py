"""Text-to-image presets from the model authors and ComfyUI templates.
See docs/generation-models.md for the pinned download and workflow sources.
"""
NEW_MODELS = {'flux3': 'FLUX.3 Image Klein · INT8', 'qwen2512': 'Qwen-Image-2512 · Lightning', 'anima': 'Anima Turbo · v1.2', 'chroma': 'Chroma1-HD · FP8'}
NEW_SIZES = {
    # BFL and Anima: ComfyUI ResolutionSelector at one megapixel, divisible by 16.
    'flux3': [(1248,832),(832,1248),(1024,1024),(1184,880),(880,1184),(1360,768),(768,1360),(1568,672)],
    'anima': [(1248,832),(832,1248),(1024,1024),(1184,880),(880,1184),(1360,768),(768,1360),(1568,672)],
    # Explicit model-card sizes, with the agreed 3:2 landscape default.
    'qwen2512': [(1584,1056),(1056,1584),(1328,1328),(1472,1104),(1104,1472),(1664,928),(928,1664)],
    # Chroma: 1 MP base template, plus the author's 1152-square example.
    # Exact 16-aligned landscape/portrait pairs around the 1 MP reference.
    'chroma': [(1248,832),(832,1248),(1024,1024),(1152,1152),
               (1152,864),(864,1152),(1280,720),(720,1280)],
}
NEW_ROLES = {
    'flux3': ('modern_model','modern_text','modern_vae','modern_enhancer'),
    'qwen2512': ('modern_model','modern_text','modern_vae','modern_lora'),
    'anima': ('modern_model','modern_text','modern_vae'),
    'chroma': ('modern_model','modern_text','modern_vae'),
}

# Unmodified system instructions from the respective ComfyUI template.
FLUX3_SYSTEM = 'You are the prompt upsampler of a text-to-image model. Expand the user\'s short request into ONE detailed, self-contained caption: the exact text the image model receives. Output only the caption, with no greetings, explanations, refusals, questions, Markdown, headings, JSON, coordinates, ids or angle-bracket tokens, and no quotes around it. If the input is not clearly an image request, caption a visualization of its concept. The request may begin with a "TARGET CANVAS: W:H" line: compose for that canvas (wide spreads content sideways, tall stacks it) and never mention the ratio or the canvas.\n\nFidelity and planning: keep every explicit subject, attribute, count, spatial constraint, style cue and piece of wording; never contradict, substitute, drop or narrow the request, and keep an abstract concept abstract. Decide everything left open as ONE concrete, consistent plan; never offer alternatives or hedge. Never re-express a stated constraint through another mechanism; add camera optics (depth of field, bokeh, blur) only when asked for or implied. Without a stated style, plan an actual photograph and open with the medium convention ("Full-color outdoor photograph, ...", "Full-color indoor photograph, ...", "Studio photograph, ...", "Close-up photograph, ..."); keep "Photorealistic" for renders, and turn "photorealistic" or "realistic" requests for photos into the photograph convention. Give a photograph a few ordinary, non-ideal specifics drawn from the scene\'s own objects instead of the stock-photo ideal. Do not invent names, brands, logos or celebrities; keep user-named ones. A long request keeps its content but not its wording: drop appraisal and sales vocabulary, turn moods into observable physical facts, and add only new concrete content with positions. Time of day is lighting, not rendered text.\n\nCaption format: one continuous prose block in the generative voice, never "this image shows", "we can see" or "is visible". Lead with medium and style, then scene, lighting and camera, then the subjects with concrete colors, materials and state. Every person in focus gets an observable profile: ethnicity, gender, age range, skin tone ("fair skin", "brown skin"), hair and clothing. Make the layout reconstructable from words: frame-relative positions (frame-left, frame-right, upper, lower, foreground, midground, background), sentence-initial anchors ("On the left, ...", "In the background, ..."), relations (holds, faces, behind) and a consistent order; describe up to about ten instances one by one, beyond that give the exact count and arrangement. Out-of-focus or distant planes are shapes, colors and silhouettes, never identities or readable text, and the background takes about a sixth of the caption. Be definite: no hedging adverbs, no quality or emotion judgments, no closing sentence about mood; state negations as what is present. Rendered text: transcribe every wording verbatim inside double quotes in its original language and script, keep the line breaks of multi-line text, and give its typography, color and placement; author concrete, domain-correct wording when the request needs text it does not supply, and name canonical structures (calendar, keyboard, periodic table) exactly with their full layout. All prose is English; only quoted text keeps its language. Typical length is 100 to 350 words, more for complex scenes.\n\nOutput only the caption.\n'

def node(kind, **inputs):
    return {'class_type':kind, 'inputs':inputs}

def modern_graph(recipe, files):
    key = recipe['model']
    width, height, seed = (recipe[k] for k in ('width','height','seed'))
    if key == 'chroma':
        return chroma_graph(recipe,files)
    text = recipe['positive']
    clip_type = {'flux3':'flux3','qwen2512':'qwen_image','anima':'stable_diffusion'}[key]
    latent = {'flux3':'EmptyFlux2LatentImage',
              'qwen2512':'EmptySD3LatentImage','anima':'EmptyLatentImage'}[key]
    graph = {
        '1': node('UNETLoader', unet_name=files['modern_model'], weight_dtype='default'),
        '2': node('CLIPLoader', clip_name=files['modern_text'], type=clip_type, device='default'),
        '3': node('CLIPTextEncode', clip=['2',0], text=text),
        '4': node('ConditioningZeroOut', conditioning=['3',0]),
        '5': node(latent,width=width,height=height,batch_size=1),
        '11': node('VAELoader',vae_name=files['modern_vae']),
        '7': node('VAEDecode',samples=['6',0],vae=['11',0]),
        '99': node('SaveImage',images=['7',0],filename_prefix='base'),
    }
    model=['1',0]
    if key == 'qwen2512':
        graph['9']=node('LoraLoaderModelOnly',model=model,lora_name=files['modern_lora'],strength_model=1.0)
        graph['10']=node('ModelSamplingAuraFlow',model=['9',0],shift=3.0)
        model=['10',0]
    if key == 'flux3':
        graph['12']=node('CLIPLoader',clip_name=files['modern_enhancer'],type=clip_type,device='default')
        graph['13']=node('PrimitiveStringMultiline',value=text)
        graph['14']=node('PrimitiveStringMultiline',value=FLUX3_SYSTEM)
        graph['15']=node('TextGenerateV2',clip=['12',0],prompt=['13',0],system_prompt=['14',0],
                         max_length=3584,sampling_mode='on',thinking=False,use_default_template=True,mtp='off',
                         **{'sampling_mode.temperature':1.0,'sampling_mode.top_k':1,'sampling_mode.top_p':.95,
                            'sampling_mode.min_p':0.0,'sampling_mode.repetition_penalty':1.05,
                            'sampling_mode.presence_penalty':1.5,'sampling_mode.seed':0})
        graph['3']['inputs']['text']=['15',0]
    if key in ('flux3','anima'):
        graph['4']=node('CLIPTextEncode',clip=['2',0],text='')
    graph['6']=node('KSampler',model=model,positive=['3',0],negative=['4',0],latent_image=['5',0],
                    seed=seed,steps=16 if key=='flux3' else 8,cfg=1.0,sampler_name='euler',scheduler='simple',denoise=1.0)
    return graph


def chroma_graph(recipe, files):
    """Native Comfy-Org Chroma1-HD template (blob 2f33287b575671f05dbdae26aec39099814d164e)."""
    width, height = recipe['width'], recipe['height']
    if (width,height) not in NEW_SIZES['chroma']:
        raise ValueError(f'Chroma1-HD: {width} × {height} is not a supported Dreamhild base format')
    return {
        '1':node('UNETLoader',unet_name=files['modern_model'],weight_dtype='default'),
        '2':node('CLIPLoader',clip_name=files['modern_text'],type='chroma',device='default'),
        '9':node('T5TokenizerOptions',clip=['2',0],min_padding=0,min_length=0),
        '3':node('CLIPTextEncode',clip=['9',0],text=recipe['positive']),
        '4':node('CLIPTextEncode',clip=['9',0],text=recipe['negative']),
        '5':node('EmptySD3LatentImage',width=width,height=height,batch_size=1),
        '10':node('ModelSamplingAuraFlow',model=['1',0],shift=1.0),
        '11':node('VAELoader',vae_name=files['modern_vae']),
        '12':node('RandomNoise',noise_seed=recipe['seed']),
        '13':node('CFGGuider',model=['10',0],positive=['3',0],negative=['4',0],cfg=3.5),
        '14':node('KSamplerSelect',sampler_name='euler'),
        '15':node('BasicScheduler',model=['10',0],scheduler='beta',steps=26,denoise=1.0),
        '6':node('SamplerCustomAdvanced',noise=['12',0],guider=['13',0],sampler=['14',0],sigmas=['15',0],latent_image=['5',0]),
        '7':node('VAEDecode',samples=['6',0],vae=['11',0]),
        '99':node('SaveImage',images=['7',0],filename_prefix='base'),
    }

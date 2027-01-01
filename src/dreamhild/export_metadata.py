"""Build the standard ComfyUI editor representation as in RestoRenate 1.5."""
PRIMITIVES = {'INT', 'FLOAT', 'STRING', 'BOOLEAN', 'COMBO', 'COMFY_DYNAMICCOMBO_V3'}


def connected(value, graph):
    return (isinstance(value, list) and len(value) == 2 and
            isinstance(value[0], str) and value[0] in graph and isinstance(value[1], int))


def editable_workflow(graph, definitions, source_name=None):
    """Translate the API graph using the running ComfyUI node definitions."""
    nodes, links = {}, []
    # Pony prompts split by BREAK have non-numeric API IDs. LiteGraph needs integers.
    ids = {key: int(key) for key in graph if key.isdecimal()}
    next_id = max(ids.values(),default=0) + 1
    for name in graph:
        if name not in ids:
            ids[name] = next_id
            next_id += 1
    row_y = 120
    for order, (key, spec) in enumerate(graph.items()):
        kind = spec['class_type']
        definition = definitions.get(kind, {})
        values = spec['inputs']
        slots, widgets = [], []
        fields = {}
        field_groups = definition.get('input', {})
        field_order = definition.get('input_order', {})
        for group in ('required', 'optional'):
            inputs = field_groups.get(group, {})
            for name in field_order.get(group, inputs):
                if name not in inputs:
                    continue
                signature = inputs[name]
                if signature[0] == 'COMFY_AUTOGROW_V3':
                    template = signature[1]['template']
                    field, = (item for group in template['input'].values() for item in group.values())
                    prefix = name + '.'
                    fields.update((key, field) for key in values if key.startswith(prefix))
                else:
                    fields[name] = signature
                    if signature[0] == 'COMFY_DYNAMICCOMBO_V3':
                        option = next((item for item in signature[1]['options']
                                       if item['key'] == values.get(name)), None)
                        if option:
                            fields.update((f'{name}.{child}', spec)
                                          for group in option['inputs'].values() for child, spec in group.items())
        for name in (*fields, *(name for name in values if name not in fields)):
            signature = fields.get(name, ('*',))
            field_type = signature[0]
            options = signature[1] if len(signature) > 1 else {}
            is_widget = (isinstance(field_type, list) or field_type in PRIMITIVES) and not options.get('forceInput')
            value = values.get(name, options.get('default'))
            is_link = connected(value, graph)
            if is_widget:
                if value is None or is_link:
                    choices = field_type if isinstance(field_type, list) else options.get('options', [])
                    if field_type == 'COMFY_DYNAMICCOMBO_V3':
                        choices = [option['key'] for option in choices]
                    value = options.get('default', choices[0] if choices else None)
                if kind == 'LoadImage' and name == 'image' and source_name:
                    value = source_name
                widgets.append(value)
                if options.get('control_after_generate'):
                    widgets.append('fixed')
                if options.get('image_upload'):
                    widgets.append('image')
            if not is_widget or is_link:
                slot_type = field_type if isinstance(field_type, str) else 'COMBO'
                slot = {'name': name, 'type': slot_type, 'link': None}
                if is_link:
                    origin, output = values[name]
                    link_id = len(links) + 1
                    slot['link'] = link_id
                    links.append([link_id, ids[origin], output, ids[key], len(slots), slot_type])
                    if is_widget:
                        slot['widget'] = {'name': name}
                slots.append(slot)
        outputs = [{'name': name, 'type': kind, 'links': [], 'slot_index': slot}
                   for slot, (name, kind) in enumerate(zip(definition.get('output_name', definition.get('output', [])),
                                                          definition.get('output', [])))]
        if order and order % 5 == 0:
            row_y = max(n['pos'][1] + n['size'][1] for n in nodes.values()) + 100
        nodes[ids[key]] = {'id': ids[key], 'type': spec['class_type'], 'pos': [40 + order % 5 * 350, row_y],
                           'size': [310, max(240, 56+26*(len(slots)+len(widgets)))], 'flags': {}, 'order': order, 'mode': 0,
                           'inputs': slots, 'outputs': outputs, 'properties': {'Node name for S&R': spec['class_type']},
                           'widgets_values': widgets}
    for link_id, origin, slot, _, _, _ in links:
        outputs = nodes[origin]['outputs']
        if slot < len(outputs):
            outputs[slot]['links'].append(link_id)
    return {'last_node_id': max(nodes, default=0), 'last_link_id': len(links), 'nodes': list(nodes.values()),
            'links': links, 'groups': [], 'config': {}, 'extra': {'ds': {'scale': 0.75, 'offset': [0, 0]}},
            'version': 0.4}

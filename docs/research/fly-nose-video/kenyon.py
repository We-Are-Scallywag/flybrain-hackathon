"""Render the 2,597 Kenyon-cell activity bits for a one-shot, synthetic replay."""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant

OUT = Path(__file__).parent
FONT = 'LiberationSans-Regular.ttf'

def font(size):
    return ImageFont.truetype(FONT, size)

def main():
    model = FlyNose(load_variant('connectome'), seed=0)
    model.learn([Advert(('uuid:00000000-0000-4000-8000-000000000001',), -60)])
    cases = [('Teaching window', 1, -60), ('Weaker target', 1, -70), ('Louder decoy', 2, -50)]
    image = Image.new('RGB', (1600, 900), '#102625')
    draw = ImageDraw.Draw(image)
    draw.text((72,52),'Fly Nose   /   Circuit replay',fill='#87dbce',font=font(27))
    draw.text((72,112),'One window teaches a pattern of active cells',fill='#fff7e5',font=font(52))
    draw.text((72,205),'Each square is one of the 2,597 Kenyon cells. Cell order is fixed across all three inputs.',fill='#c3cebf',font=font(27))
    results=[]
    for i,(label,number,rssi) in enumerate(cases):
        token = f'uuid:00000000-0000-4000-8000-{number:012d}'
        smell = model.sniff([Advert((token,), rssi)])
        left = 72 + 500*i
        draw.text((left,300),label,fill='#fff7e5',font=font(31))
        draw.text((left,350),f'{rssi} dBm',fill='#a1b8ab',font=font(24))
        assert len(smell.kc_active)==53*49
        for j,active in enumerate(smell.kc_active):
            x,y=left+(j%53)*8,421+(j//53)*6
            color=('#fbd288' if model.pattern[j] else '#61d8cb') if active else '#304440'
            draw.rectangle((x,y,x+5,y+3),fill=color)
        draw.text((left,735),f'Similarity   {smell.approach:.2f}',fill='#fff7e5',font=font(29))
        results.append(dict(case=label,token=token,rssi=rssi,approach=smell.approach,active=int(smell.kc_active.sum())))
    draw.text((72,825),'Gold = active and taught      Teal = active and new      |      Synthetic enrolled inputs, presented separately',fill='#bbccc3',font=font(24))
    image.save(OUT/'kenyon-replay.png')
    (OUT/'kenyon-replay.json').write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':
    main()

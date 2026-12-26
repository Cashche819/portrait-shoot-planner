"""Local reading prompts for the visible Chinese slide copy. Never rewrite input."""
import re

# A match is a reason to reread in context, never a rejection.
VAGUE = re.compile(r'氛围感拉满|故事感拉满|(?:打造|营造|演绎|诠释|展现|释放)(?:出)?(?:高级感|松弛感|氛围感|故事感)|赋能|情绪张力')
METAPHOR = re.compile(r'让.{1,8}(?:说话|呼吸|慢半拍|先动)|留出风的方向|(?:把|将).{1,8}(?:交给风|写进|藏进时光)|定格美好|光影交织')
CAMERA = re.compile(r'机位|快门|光圈|曝光补偿|对焦|构图|连拍|仰拍|俯拍|横幅|竖幅|取景器')
FILLER = re.compile(r'^(?:下面(?:将|为)|接下来我们|让我们一起|本页(?:将|展示|介绍)|本次升级|以上就是)')
EMPTY_CUE = re.compile(r'^(?:自然一点|放松一点|有点故事感|随意一点|松弛一点|自由发挥)[。！! ]*$')


def review(pages, data):
    """Use final page numbers after filtering and pagination. Skip notes and credits."""
    prompts = []
    station = {}
    for number, page in enumerate(pages, 1):
        kind, title = page['type'], page['title']
        def flag(field, why):
            prompts.append(dict(page=number, field=field, reason=why))

        def read(field, text):
            if not isinstance(text, str):
                return
            if FILLER.search(text.strip()):
                flag(field, '删去讲解文稿的开场，直接写现场要用的信息')
            if VAGUE.search(text):
                flag(field, '核对是否有具体动作或画面依据，保留原话')

        read('标题', title)
        if kind=='show' and page.get('kind') in ('clientCover','guidance','wardrobe','preparation','itinerary'):
            visible=' '.join([title,*[v for row in page['items'] for v in row]])
            if CAMERA.search(visible) or re.search(r'赴约|约会|心动|只属于你|做我的|奔赴|请务必配合|大片保证|最美的你|交给我就好',visible):
                flag('客人版','删掉亲密设定、宣传和技术术语，说明怎样试拍、准备或调整')
        if kind=='show' and page.get('kind') in ('welcome','story'):
            invitation=' '.join([title,*[v for row in page['items'] for v in row]])
            if CAMERA.search(invitation) or re.search(r'请务必|必须|届时|按要求|注意事项|按时抵达|拍摄流程|配合摄影师|拍摄须知|情绪价值|做最好的自己|松弛感拉满',invitation):
                flag('客人版','换成照片里能看见的瞬间。时间和要求留到最后，技术提示留给摄影师')
            if page.get('kind')=='story' and re.search(r'抬头|低头|转身|看镜头|收下巴|挺胸|看我',invitation) and not re.search('我会|我想|我们|咱们|想试|要是|如果',invitation):
                flag('客人版','读起来像摆姿口令吗？写摄影师想留下的神情，给对方选择')
        if kind == 'site':
            station = {}
            i = page['index']
            read('现场重点', data['sections'][i]['heading'])
            if page.get('music_line'):
                read('音乐引导', data['sections'][i]['music']['cue'])
            for key in ('camera', 'fallback'):
                read(key, data['loc'][i][key])
        elif kind == 'front':
            for line in data['front'][1:]:
                read('封面', line)
        elif kind == 'route':
            read('转场', data['route'][1])
        elif kind in ('digest','show'):
            for row in page['items']:
                for value in row:read('正文',value)
        elif kind == 'info':
            for i, (label, line) in enumerate(page['items'], 1):
                read(f'小标题{i}', label)
                read(f'正文{i}', line)
        elif kind=='prep':
            for label,lines in page['groups']:
                for line in lines:read(label,line)
        elif kind in ('comparison', 'pose','board'):
            read('摄影提示', page['tip'])
            read('现场调整', page.get('how'))
            if kind in ('pose','board'):
                key = re.sub(r'[\s，。！？、·]+', '', title)
                first = station.setdefault(key, number)
                if first != number:
                    flag('标题', f'和本站第 {first} 页同名，看看动作或机位有何区别')
                if METAPHOR.search(title):
                    flag('标题', '看标题能否找到具体动作或拍法')
            # The last image in the directing layout is the site, not a pose.
            photos = page['photos'][:-1] if page.get('badge') or kind=='board' else page['photos']
            for i, photo in enumerate(photos, 1):
                cue = photo['caption'].strip()
                field = f'图{i}口令' if kind in ('pose','board') else f'图{i}说明'
                read(field, cue)
                if kind in ('pose','board'):
                    if CAMERA.search(cue):
                        flag(field, '检查是否把摄影师的操作说给了模特')
                    if EMPTY_CUE.fullmatch(cue):
                        flag(field, '说清模特下一步怎么做')
    return prompts

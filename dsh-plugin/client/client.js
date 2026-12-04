/**
 * dsh-plugin-exam-review-pack · 客户端半
 *
 * 输入框下方一栏「📥 批量导入」：填目标 / 用时 / 资料路径 / 附加要求 / 体积，
 * 生成任务指令并复制到剪贴板（唯一稳定出口，见 README）。
 *
 * 布局：卡片 = 头部（固定）+ 内容（滚动）+ 底部按钮（固定），避免长表单把按钮顶出屏幕。
 * 只在 conversation.composer.dock 与 conversation.hero.options 挂载；会话头部不再挂按钮。
 */
window.__ModuleLoader__.load({
	id: "dsh-plugin-exam-review-pack",
	factory(require) {
		const React = require('react');
		const h = React.createElement;
		const { useState } = React;

		const inject = ['slots'];

		const C = {
			text: 'CanvasText', bg: 'Canvas', field: 'Field', fieldText: 'FieldText',
			border: 'color-mix(in srgb, CanvasText 18%, transparent)',
			line: 'color-mix(in srgb, CanvasText 12%, transparent)',
			muted: 'color-mix(in srgb, CanvasText 58%, transparent)',
			accent: 'Highlight', accentText: 'HighlightText',
			on: 'color-mix(in srgb, Highlight 14%, transparent)',
			warn: '#c0392b',
		};

		const S = {
			btn: {
				display: 'inline-flex', alignItems: 'center', gap: '6px', height: '28px',
				padding: '0 10px', borderRadius: '8px', border: '1px solid ' + C.border,
				background: C.bg, color: C.text, fontSize: '12.5px', font: 'inherit',
				cursor: 'pointer', whiteSpace: 'nowrap',
			},
			backdrop: {
				position: 'fixed', inset: 0, zIndex: 90, background: 'rgba(0,0,0,.42)',
				display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '20px',
			},
			card: {
				width: 'min(560px, 100%)', maxHeight: 'min(84vh, 720px)',
				display: 'flex', flexDirection: 'column', overflow: 'hidden',
				borderRadius: '16px', background: C.bg, color: C.text,
				border: '1px solid ' + C.border,
				boxShadow: '0 20px 56px rgba(0,0,0,.38)',
				fontSize: '13px', lineHeight: 1.6,
			},
			head: { padding: '20px 22px 12px', borderBottom: '1px solid ' + C.line },
			title: { margin: 0, fontSize: '15.5px', fontWeight: 600 },
			sub: { margin: '4px 0 0', fontSize: '12px', color: C.muted },
			body: { padding: '4px 22px 18px', overflowY: 'auto', flex: '1 1 auto' },
			grid2: { display: 'grid', gridTemplateColumns: '1.4fr 0.9fr', gap: '10px' },
			label: { display: 'block', margin: '14px 0 6px', fontSize: '12px', fontWeight: 600, color: C.muted },
			help: { marginTop: '5px', fontSize: '11.5px', color: C.muted },
			input: {
				width: '100%', boxSizing: 'border-box', padding: '8px 10px', borderRadius: '9px',
				fontSize: '13px', font: 'inherit', border: '1px solid ' + C.border,
				background: C.field, color: C.fieldText, outline: 'none',
			},
			row: { display: 'flex', flexWrap: 'wrap', gap: '6px', alignItems: 'center' },
			chip: (on) => ({
				padding: '3px 10px', borderRadius: '999px', fontSize: '12px', cursor: 'pointer',
				font: 'inherit', color: C.text, background: on ? C.on : 'transparent',
				border: '1px solid ' + (on ? C.accent : C.border),
			}),
			media: { display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '8px' },
			radio: (on) => ({
				padding: '9px 10px', borderRadius: '10px', cursor: 'pointer', textAlign: 'left',
				border: '1px solid ' + (on ? C.accent : C.border),
				background: on ? C.on : 'transparent', color: C.text, font: 'inherit',
			}),
			foot: {
				display: 'flex', justifyContent: 'flex-end', gap: '8px',
				padding: '12px 22px', borderTop: '1px solid ' + C.line,
				background: C.bg, flex: '0 0 auto',
			},
			primary: {
				padding: '8px 18px', borderRadius: '9px', cursor: 'pointer', fontSize: '13px',
				font: 'inherit', border: '1px solid ' + C.accent,
				background: C.accent, color: C.accentText,
			},
			ghost: {
				padding: '8px 16px', borderRadius: '9px', cursor: 'pointer', fontSize: '13px',
				font: 'inherit', border: '1px solid ' + C.border,
				background: 'transparent', color: C.text,
			},
			status: (kind) => ({
				marginTop: '12px', padding: '8px 10px', borderRadius: '8px', fontSize: '12.5px',
				whiteSpace: 'pre-wrap', color: kind === 'bad' ? C.warn : '#1a7f37',
				background: kind === 'bad' ? 'rgba(192,57,43,.10)' : 'rgba(26,127,55,.10)',
				border: '1px solid ' + (kind === 'bad' ? 'rgba(192,57,43,.32)' : 'rgba(26,127,55,.32)'),
			}),
			pre: {
				marginTop: '8px', padding: '10px 12px', borderRadius: '8px', maxHeight: '160px',
				overflow: 'auto', whiteSpace: 'pre-wrap', fontSize: '12px',
				background: C.field, color: C.fieldText, border: '1px solid ' + C.border,
			},
		};

		const EXTRAS = ['只看计算', '名词解释为主', '开卷 / 可带公式表', '只考客观题', '不赶时间', '整门课'];
		const MEDIA = [
			['core', 'core', '只嵌 A 级与计算题页'],
			['embed', 'embed', '全部引用页都嵌'],
			['link', 'link', '不嵌图，最小'],
		];

		function apply(ctx) {
			function Button() {
				const [open, setOpen] = useState(false);
				return h(React.Fragment, null,
					h('button', {
						type: 'button', style: S.btn,
						title: '填写目标 / 用时 / 路径 / 附加要求 / 体积，生成并复制任务指令',
						onClick: function () { setOpen(true); },
					}, '📥', h('span', null, '批量导入')),
					open ? h(Form, { onClose: function () { setOpen(false); } }) : null
				);
			}

			function Form(props) {
				const [target, setTarget] = useState('');
				const [hours, setHours] = useState('5');
				const [path, setPath] = useState('');
				const [extras, setExtras] = useState([]);
				const [other, setOther] = useState('');
				const [media, setMedia] = useState('core');
				const [status, setStatus] = useState(null);
				const [preview, setPreview] = useState('');

				const toggle = (name) => setExtras((cur) => cur.includes(name) ? cur.filter((x) => x !== name) : cur.concat([name]));

				const compose = () => {
					const hr = Number(hours);
					const mediaLabel = media === 'core' ? 'core（默认，只嵌关键页）'
						: media === 'embed' ? 'embed（全嵌）' : 'link（不嵌图，最小）';
					const all = extras.concat(other.trim() ? [other.trim()] : []);
					return [
						'整理 ' + target.trim() + '，预计复习 ' + hr + ' 小时。',
						path.trim() ? '资料路径：' + path.trim() : '资料：请先用 ingest 清点工作区/附件，再开始。',
						all.length ? '附加要求：' + all.join('、') : '',
						'索引体积：--media ' + media + '（' + mediaLabel + '）；产物要 PDF，不要 HTML。',
						'请按 exam-review-pack 流程执行：ingest 清点 → budget(' + hr + ') → 抽点定级写 01–05 → build_pack(media="' + media + '") 过质量门。',
					].filter(Boolean).join('\n\n');
				};

				const copyAndClose = async () => {
					if (!target.trim()) { setStatus({ kind: 'bad', text: '先填目标：哪门课 / 第几章' }); return; }
					const hr = Number(hours);
					if (!isFinite(hr) || hr <= 0) { setStatus({ kind: 'bad', text: '用时填正数（小时）' }); return; }
					const text = compose();
					try {
						await navigator.clipboard.writeText(text);
						props.onClose();
					} catch (e) {
						setPreview(text);
						setStatus({
							kind: 'bad',
							text: '剪贴板不可用（' + (e && e.message ? e.message : e) + '），请手动复制下面的文本：',
						});
					}
				};

				return h('div', {
					style: S.backdrop,
					onClick: (ev) => { if (ev.target === ev.currentTarget) props.onClose(); },
				},
					h('div', { style: S.card },
						h('div', { style: S.head },
							h('h3', { style: S.title }, '批量导入 · 生成整理任务'),
							h('p', { style: S.sub }, '点「复制并关闭」，到输入框 Ctrl+V 粘贴，再发送。')
						),

						h('div', { style: S.body },
							h('div', { style: S.grid2 },
								h('div', null,
									h('label', { style: S.label }, '目标（课程 / 章节）'),
									h('input', {
										style: S.input, value: target, placeholder: '金属相变 第4章 马氏体转变',
										onChange: (e) => setTarget(e.target.value),
									})
								),
								h('div', null,
									h('label', { style: S.label }, '用时（小时）'),
									h('input', {
										style: S.input, value: hours, inputMode: 'decimal', placeholder: '5',
										onChange: (e) => setHours(e.target.value),
									})
								)
							),

							h('label', { style: S.label }, '资料路径（留空则让 AI 自己找）'),
							h('input', {
								style: S.input, value: path, placeholder: 'E:\\资料备份\\专业课\\金属相变',
								onChange: (e) => setPath(e.target.value),
							}),
							h('div', { style: S.help }, '文件夹会整个扫；多份用分号隔开。'),

							h('label', { style: S.label }, '附加要求'),
							h('div', { style: S.row },
								EXTRAS.map((name) => h('button', {
									type: 'button', key: name, style: S.chip(extras.includes(name)),
									onClick: () => toggle(name),
								}, name))
							),
							h('input', {
								style: Object.assign({}, S.input, { marginTop: '8px' }), value: other,
								placeholder: '其他要求（可留空），例：第 3 节不考',
								onChange: (e) => setOther(e.target.value),
							}),

							h('label', { style: S.label }, '索引体积'),
							h('div', { style: S.media },
								MEDIA.map((m) => h('button', {
									type: 'button', key: m[0], style: S.radio(media === m[0]),
									onClick: () => setMedia(m[0]),
								},
									h('div', { style: { fontWeight: 600, fontSize: '12.5px' } }, m[1]),
									h('div', { style: { fontSize: '11px', color: C.muted, marginTop: '2px' } }, m[2])
								))
							),

							status ? h('div', { style: S.status(status.kind) }, status.text) : null,
							preview ? h('div', { style: S.pre }, preview) : null
						),

						h('div', { style: S.foot },
							h('button', { type: 'button', style: S.ghost, onClick: props.onClose }, '取消'),
							h('button', { type: 'button', style: S.primary, onClick: copyAndClose }, '复制并关闭')
						)
					)
				);
			}

			function mount(slotName, id, order) {
				try {
					ctx.slots.inject(slotName, () => ctx.slots.register({ name: slotName, id: id, order: order }, Button));
				} catch (e) { /* slot 不存在时忽略 */ }
			}

			// 只挂输入框区域：会话头部那个按钮已按用户要求去掉
			mount('conversation.composer.dock', 'exam-review-pack-import', 40);
			mount('conversation.hero.options', 'exam-review-pack-import-hero', 40);
		}

		return { inject, apply };
	},
});

/**
 * dsh-plugin-exam-review-pack · 客户端半
 *
 * 输入框附近一个「📥 批量导入」：填目标 / 用时 / 资料路径 / 附加要求 / 体积，
 * 生成一段任务指令并**尽量写进输入框**（不自动发送）。
 *
 * 写入是三级兜底，且会把真实结果写回面板：
 *   1) 宿主会话服务 conversation.input.for(scope).setDraft()
 *   2) 页面上的 textarea / contenteditable 直接设值并派发 input
 *   3) 复制到剪贴板，提示 Ctrl+V
 *
 * 不使用 jsx()/jsxs()：React 19 的 jsx 第三参是 key，不是 children。
 */
window.__ModuleLoader__.load({
	id: "dsh-plugin-exam-review-pack",
	factory(require) {
		const React = require('react');
		const h = React.createElement;
		const { useState, useRef, useLayoutEffect } = React;

		const inject = ['slots', 'sessions', 'conversation'];

		const C = {
			text: 'CanvasText', bg: 'Canvas', field: 'Field', fieldText: 'FieldText',
			border: 'color-mix(in srgb, CanvasText 22%, transparent)',
			muted: 'color-mix(in srgb, CanvasText 62%, transparent)',
			accent: 'Highlight', accentText: 'HighlightText',
			on: 'color-mix(in srgb, Highlight 16%, transparent)',
			ok: '#1a7f37', bad: '#c0392b',
		};

		const S = {
			btn: {
				display: 'inline-flex', alignItems: 'center', gap: '6px', height: '28px',
				padding: '0 10px', borderRadius: '8px', border: '1px solid ' + C.border,
				background: C.bg, color: C.text, fontSize: '12.5px', font: 'inherit',
				cursor: 'pointer', whiteSpace: 'nowrap',
			},
			backdrop: {
				position: 'fixed', inset: 0, zIndex: 90, background: 'rgba(0,0,0,.45)',
				display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '24px',
			},
			card: {
				width: 'min(600px, 100%)', maxHeight: '88vh', overflow: 'auto',
				borderRadius: '14px', padding: '18px 20px 16px', background: C.bg,
				color: C.text, border: '1px solid ' + C.border,
				boxShadow: '0 18px 48px rgba(0,0,0,.35)', fontSize: '13px', lineHeight: 1.65,
			},
			h: { margin: '0 0 4px', fontSize: '15px', fontWeight: 600, color: C.text },
			sub: { margin: '0 0 12px', fontSize: '12px', color: C.muted },
			label: { display: 'block', margin: '14px 0 6px', fontSize: '12.5px', fontWeight: 600, color: C.text },
			help: { marginTop: '4px', fontSize: '11.5px', color: C.muted },
			input: {
				width: '100%', boxSizing: 'border-box', padding: '7px 9px', borderRadius: '8px',
				fontSize: '13px', font: 'inherit', border: '1px solid ' + C.border,
				background: C.field, color: C.fieldText, outline: 'none',
			},
			row: { display: 'flex', flexWrap: 'wrap', gap: '6px', alignItems: 'center' },
			chip: (on) => ({
				padding: '4px 10px', borderRadius: '999px', fontSize: '12px', cursor: 'pointer',
				font: 'inherit', color: C.text, background: on ? C.on : 'transparent',
				border: '1px solid ' + (on ? C.accent : C.border),
			}),
			radio: (on) => ({
				flex: '1 1 160px', padding: '8px 10px', borderRadius: '9px', cursor: 'pointer',
				border: '1px solid ' + (on ? C.accent : C.border),
				background: on ? C.on : 'transparent', textAlign: 'left', color: C.text, font: 'inherit',
			}),
			foot: { display: 'flex', justifyContent: 'flex-end', gap: '8px', marginTop: '18px' },
			primary: {
				padding: '7px 16px', borderRadius: '8px', cursor: 'pointer', fontSize: '13px',
				font: 'inherit', border: '1px solid ' + C.accent, background: C.accent, color: C.accentText,
			},
			ghost: {
				padding: '7px 14px', borderRadius: '8px', cursor: 'pointer', fontSize: '13px',
				font: 'inherit', border: '1px solid ' + C.border, background: 'transparent', color: C.text,
			},
			status: (kind) => ({
				marginTop: '12px', padding: '8px 10px', borderRadius: '8px', fontSize: '12.5px',
				whiteSpace: 'pre-wrap', color: kind === 'bad' ? C.bad : C.ok,
				background: kind === 'bad' ? 'rgba(192,57,43,.10)' : 'rgba(26,127,55,.10)',
				border: '1px solid ' + (kind === 'bad' ? 'rgba(192,57,43,.35)' : 'rgba(26,127,55,.35)'),
			}),
		};

		const EXTRAS = ['只看计算', '名词解释为主', '开卷 / 可带公式表', '只考客观题', '不赶时间（详细版）', '整门课'];
		const MEDIA = [
			['core', 'core（推荐）', '只嵌 A 级与计算题的课件页，约 2–3 MB'],
			['embed', 'embed', '所有引用页都嵌，最大'],
			['link', 'link', '不嵌图，链原文件，最小；整门课用它'],
		];

		function apply(ctx) {
			function Button() {
				const [open, setOpen] = useState(false);
				return h(React.Fragment, null,
					h('button', {
						type: 'button', style: S.btn,
						title: '填写目标 / 用时 / 路径 / 附加要求 / 体积，生成任务指令',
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
				const [status, setStatus] = useState(null); // {kind, text}
				const cardRef = useRef(null);

				const toggle = (name) => setExtras((cur) => cur.includes(name) ? cur.filter((x) => x !== name) : cur.concat([name]));

				const compose = () => {
					const hr = Number(hours);
					const mediaLabel = media === 'core' ? 'core（默认，只嵌关键页）'
						: media === 'embed' ? 'embed（全嵌，体积最大）' : 'link（不嵌图，最小，整门课用）';
					const all = extras.concat(other.trim() ? [other.trim()] : []);
					const lines = [
						'整理 ' + target.trim() + '，预计复习 ' + hr + ' 小时。',
						path.trim() ? '资料路径：' + path.trim() : '资料：请先用 ingest 清点工作区/附件，再开始。',
						all.length ? '附加要求：' + all.join('、') : '',
						'索引体积：--media ' + media + '（' + mediaLabel + '）；产物要 PDF，不要 HTML。',
						'请按 exam-review-pack 流程执行：ingest 清点 → budget(' + hr + ') → 抽点定级写 01–05 → build_pack(media="' + media + '") 过质量门。',
					].filter(Boolean);
					return lines.join('\n\n');
				};

				const tryHostDraft = (text) => {
					let err = '';
					try {
						const conversation = ctx.get('conversation');
						const sessionId = ctx.sessions.list.getSnapshot().current;
						if (!conversation) err = 'conversation 服务不可用';
						else if (!sessionId) err = '当前没有会话 id（新会话未建立）';
						else if (typeof conversation.input?.for !== 'function') err = 'conversation.input.for 不可用';
						else {
							conversation.input.for(ctx.sessions.scope(sessionId)).setDraft(text);
							return { ok: true, how: '会话草稿' };
						}
					} catch (e) {
						err = 'setDraft 抛错: ' + (e && e.message ? e.message : e);
					}
					return { ok: false, err: err };
				};

				const looksLikeComposer = (el) => {
					const role = el.getAttribute && (el.getAttribute('role') || '');
					if (role === 'textbox') return true;
					if (el.isContentEditable) return true;
					const ph = (el.getAttribute && (el.getAttribute('placeholder') || el.getAttribute('aria-label') || '') || '').toLowerCase();
					if (ph) return /发消息|消息|输入|询问|message|ask|prompt/.test(ph);
					return false;
				};

				const tryDom = (text) => {
					try {
						const mine = cardRef.current;
						const nodes = Array.prototype.slice.call(
							document.querySelectorAll('textarea, [contenteditable="true"]'));
						const cand = [];
						for (let i = 0; i < nodes.length; i++) {
							const el = nodes[i];
							if (mine && mine.contains(el)) continue;
							if (el.offsetParent === null) continue;
							if (el.readOnly) continue;
							if (!looksLikeComposer(el)) continue;
							if (el.clientHeight < 28) continue;
							cand.push(el);
						}
						if (!cand.length) return { ok: false, err: '没有找到看起来像输入框的元素（placeholder 不含"发消息"）' };
						const el = cand[0];
						if (el.tagName === 'TEXTAREA') {
							const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
							setter.call(el, text);
						} else {
							el.focus();
							el.textContent = text;
						}
						el.dispatchEvent(new Event('input', { bubbles: true }));
						el.dispatchEvent(new Event('change', { bubbles: true }));
						el.focus();
						return { ok: true, how: '直接写入页面输入框' };
					} catch (e) {
						return { ok: false, err: 'DOM 写入抛错: ' + (e && e.message ? e.message : e) };
					}
				};

				const copyText = async (text) => {
					try {
						await navigator.clipboard.writeText(text);
						return { ok: true, how: '已复制到剪贴板（在输入框按 Ctrl+V）' };
					} catch (e) {
						return { ok: false, err: '剪贴板不可用: ' + (e && e.message ? e.message : e) };
					}
				};

				const submit = async () => {
					if (!target.trim()) { setStatus({ kind: 'bad', text: '先写目标：哪门课 / 第几章（或“整门课”）' }); return; }
					const hr = Number(hours);
					if (!isFinite(hr) || hr <= 0) { setStatus({ kind: 'bad', text: '期望用时要填正数（小时），例如 5' }); return; }
					const text = compose();

					const a = tryHostDraft(text);
					const b = a.ok ? { ok: false, err: '' } : tryDom(text);
					const detail = [a.err, b.err].filter(Boolean).join('；');

					if (a.ok || b.ok) {
						setStatus({
							kind: 'ok',
							text: '已写入（' + (a.ok ? a.how : b.how) + '）。\n'
								+ '请看一眼输入框：有内容就直接发送；没看到就点下面的「复制」再 Ctrl+V。',
						});
						return;
					}

					const c = await copyText(text);
					setStatus({
						kind: c.ok ? 'ok' : 'bad',
						text: (c.ok ? '没能写进输入框，' + c.how + '。' : '写入失败，剪贴板也不可用。')
							+ '\n原因：' + (detail || c.err || '未知'),
					});
				};

				return h('div', {
					style: S.backdrop,
					onClick: (ev) => { if (ev.target === ev.currentTarget) props.onClose(); },
				},
					h('div', { style: S.card, ref: cardRef },
						h('h3', { style: S.h }, '批量导入 · 生成整理任务'),
						h('p', { style: S.sub }, '填完点「写入输入框」；不自动发送，你确认后自己点发送。'),

						h('label', { style: S.label }, '1. 目标（课程 / 章节）'),
						h('input', {
							style: S.input, value: target, placeholder: '例：金属相变 第4章 马氏体转变',
							onChange: (e) => setTarget(e.target.value),
						}),

						h('label', { style: S.label }, '2. 期望复习用时（小时）'),
						h('input', {
							style: S.input, value: hours, inputMode: 'decimal', placeholder: '例：5',
							onChange: (e) => setHours(e.target.value),
						}),

						h('label', { style: S.label }, '3. 资料路径（文件夹或文件，留空则让 AI 自己找）'),
						h('input', {
							style: S.input, value: path,
							placeholder: '例：E:\\资料备份\\专业课\\金属相变',
							onChange: (e) => setPath(e.target.value),
						}),
						h('div', { style: S.help }, '可以写文件夹（会整个扫）或具体文件；多份用分号隔开。'),

						h('label', { style: S.label }, '4. 附加要求（可多选，也可自己写）'),
						h('div', { style: S.row },
							EXTRAS.map((name) => h('button', {
								type: 'button', key: name, style: S.chip(extras.includes(name)),
								onClick: () => toggle(name),
							}, name))
						),
						h('input', {
							style: Object.assign({}, S.input, { marginTop: '6px' }), value: other,
							placeholder: '其他要求（可留空），例：第 3 节不考、要中英术语对照',
							onChange: (e) => setOther(e.target.value),
						}),

						h('label', { style: S.label }, '5. 索引体积'),
						h('div', { style: S.row },
							MEDIA.map((m) => h('button', {
								type: 'button', key: m[0], style: S.radio(media === m[0]),
								onClick: () => setMedia(m[0]),
							},
								h('div', { style: { fontWeight: 600 } }, m[1]),
								h('div', { style: { fontSize: '11.5px', color: C.muted } }, m[2])
							))
						),

						status ? h('div', { style: S.status(status.kind) }, status.text) : null,

						h('div', { style: S.foot },
							h('button', {
								type: 'button', style: S.ghost,
								onClick: submit,
							}, '试写入输入框'),
							h('button', { type: 'button', style: S.ghost, onClick: props.onClose }, '关闭'),
							h('button', {
								type: 'button', style: S.primary,
								onClick: async () => {
									if (!target.trim()) { setStatus({ kind: 'bad', text: '先填目标' }); return; }
									const hr = Number(hours);
									if (!isFinite(hr) || hr <= 0) { setStatus({ kind: 'bad', text: '用时填正数（小时）' }); return; }
									const r = await copyText(compose());
									if (r.ok) props.onClose();
									else setStatus({ kind: 'bad', text: r.err });
								},
							}, '复制并关闭')
						)					)
				);
			}

			function mount(slotName, id, order) {
				try {
					ctx.slots.inject(slotName, () => ctx.slots.register({ name: slotName, id: id, order: order }, Button));
				} catch (e) { /* slot 不存在时忽略 */ }
			}

			mount('conversation.composer.dock', 'exam-review-pack-import', 40);
			mount('conversation.hero.options', 'exam-review-pack-import-hero', 40);
			mount('conversation.session.header.actions', 'exam-review-pack-import-h', 40);
		}

		return { inject, apply };
	},
});

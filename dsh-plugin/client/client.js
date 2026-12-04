/**
 * dsh-plugin-exam-review-pack · 客户端半
 *
 * 输入框下方一栏「📥 批量导入」：点开表单一次填完
 *   目标 · 期望用时 · 资料（路径或选择文件）· 附加要求 · 索引体积
 * 提交只写入输入框，不自动发送。
 *
 * 注意：一律用 React.createElement，不用 jsx()/jsxs() ——
 * React 19 的 jsx runtime 第三个参数是 key 而不是 children，写成第三个参数会让所有文字消失。
 */
window.__ModuleLoader__.load({
	id: "dsh-plugin-exam-review-pack",
	factory(require) {
		const React = require('react');
		const h = React.createElement;
		const { useState, useEffect, useRef } = React;

		const inject = ['slots', 'sessions', 'conversation'];

		// 颜色全部用系统色，自动跟随浅色 / 深色主题
		const C = {
			text: 'CanvasText',
			bg: 'Canvas',
			field: 'Field',
			fieldText: 'FieldText',
			border: 'color-mix(in srgb, CanvasText 22%, transparent)',
			muted: 'color-mix(in srgb, CanvasText 62%, transparent)',
			accent: 'Highlight',
			accentText: 'HighlightText',
			chipOn: 'color-mix(in srgb, Highlight 18%, transparent)',
		};

		const S = {
			btn: {
				display: 'inline-flex', alignItems: 'center', gap: '6px',
				height: '28px', padding: '0 10px', borderRadius: '8px',
				border: '1px solid ' + C.border, background: C.bg, color: C.text,
				fontSize: '12.5px', cursor: 'pointer', whiteSpace: 'nowrap', font: 'inherit',
			},
			backdrop: {
				position: 'fixed', inset: 0, zIndex: 90, background: 'rgba(0,0,0,.45)',
				display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '24px',
			},
			card: {
				width: 'min(600px, 100%)', maxHeight: '86vh', overflow: 'auto',
				borderRadius: '14px', padding: '18px 20px 16px',
				background: C.bg, color: C.text, border: '1px solid ' + C.border,
				boxShadow: '0 18px 48px rgba(0,0,0,.35)',
				fontSize: '13px', lineHeight: 1.65,
			},
			h: { margin: '0 0 4px', fontSize: '15px', fontWeight: 600, color: C.text },
			sub: { margin: '0 0 14px', fontSize: '12px', color: C.muted },
			label: { display: 'block', margin: '14px 0 6px', fontSize: '12.5px', fontWeight: 600, color: C.text },
			help: { fontSize: '11.5px', color: C.muted },
			input: {
				width: '100%', boxSizing: 'border-box', padding: '7px 9px', borderRadius: '8px',
				fontSize: '13px', font: 'inherit', border: '1px solid ' + C.border,
				background: C.field, color: C.fieldText, outline: 'none',
			},
			area: {
				width: '100%', boxSizing: 'border-box', padding: '7px 9px', borderRadius: '8px',
				fontSize: '13px', font: 'inherit', border: '1px solid ' + C.border,
				background: C.field, color: C.fieldText, outline: 'none',
				minHeight: '66px', resize: 'vertical',
			},
			row: { display: 'flex', flexWrap: 'wrap', gap: '6px', alignItems: 'center' },
			chip: (on) => ({
				padding: '4px 10px', borderRadius: '999px', fontSize: '12px', cursor: 'pointer',
				font: 'inherit', color: C.text,
				border: '1px solid ' + (on ? C.accent : C.border),
				background: on ? C.chipOn : 'transparent',
			}),
			radio: (on) => ({
				flex: '1 1 160px', padding: '8px 10px', borderRadius: '9px', cursor: 'pointer',
				border: '1px solid ' + (on ? C.accent : C.border),
				background: on ? C.chipOn : 'transparent',
				textAlign: 'left', color: C.text, font: 'inherit',
			}),
			foot: { display: 'flex', justifyContent: 'flex-end', gap: '8px', marginTop: '18px' },
			primary: {
				padding: '7px 16px', borderRadius: '8px', cursor: 'pointer', fontSize: '13px', font: 'inherit',
				border: '1px solid ' + C.accent, background: C.accent, color: C.accentText,
			},
			ghost: {
				padding: '7px 14px', borderRadius: '8px', cursor: 'pointer', fontSize: '13px', font: 'inherit',
				border: '1px solid ' + C.border, background: 'transparent', color: C.text,
			},
			err: { marginTop: '10px', fontSize: '12.5px', color: '#c0392b' },
		};

		const EXTRAS = ['只看计算', '名词解释为主', '开卷 / 可带公式表', '只考客观题', '不赶时间（详细版）', '整门课'];
		const MEDIA = [
			['core', 'core（推荐）', '只嵌 A 级与计算题的课件页，约 2–3 MB'],
			['embed', 'embed', '所有引用页都嵌，最大，但点页码一定有效'],
			['link', 'link', '不嵌图，链原文件，最小；整门课用它'],
		];

		function apply(ctx) {
			function BatchImportButton() {
				const [open, setOpen] = useState(false);
				return h(React.Fragment, null,
					h('button', {
						type: 'button', style: S.btn,
						title: '一次填完：目标 / 用时 / 资料 / 附加要求 / 体积',
						onClick: function () { setOpen(true); },
					}, '📥', h('span', null, '批量导入')),
					open ? h(BatchImportForm, { onClose: function () { setOpen(false); } }) : null
				);
			}

			function BatchImportForm(props) {
				const [target, setTarget] = useState('');
				const [hours, setHours] = useState('5');
				const [files, setFiles] = useState('');
				const [extras, setExtras] = useState([]);
				const [other, setOther] = useState('');
				const [media, setMedia] = useState('core');
				const [err, setErr] = useState('');
				const [fallback, setFallback] = useState('');
				const cardRef = useRef(null);
				const [dragging, setDragging] = useState(false);

				const toggle = function (name) {
					setExtras(function (cur) {
						return cur.indexOf(name) >= 0
							? cur.filter(function (x) { return x !== name; })
							: cur.concat([name]);
					});
				};

				const pickFiles = function (ev) {
					const list = ev.target.files || [];
					ev.target.value = '';
					absorbFiles(list);
				};

				let uploadBase = null;
				const findUploadBase = async function () {
					if (uploadBase) return uploadBase;
					for (let port = 8765; port <= 8774; port++) {
						try {
							const ctl = new AbortController();
							const timer = setTimeout(function () { ctl.abort(); }, 900);
							const res = await fetch('http://127.0.0.1:' + port + '/ping', { signal: ctl.signal });
							clearTimeout(timer);
							if (res.ok) {
								const j = await res.json();
								if (j && j.ok) { uploadBase = 'http://127.0.0.1:' + port; return uploadBase; }
							}
						} catch (e) { /* 该端口不可用，试下一个 */ }
					}
					return null;
				};

				const absorbFiles = async function (fileList) {
					const list = Array.from(fileList || []);
					if (!list.length) return;
					setErr('正在上传 ' + list.length + ' 个文件…');
					const base = await findUploadBase();
					if (!base) {
						setErr('本地上传端口（8765-8774）没起来：请确认 MCP 服务器 exam-review-pack 正在运行；'
							+ '也可以手写路径，或把文件拖进输入框作为附件。');
						return;
					}
					const got = [];
					const failed = [];
					for (const f of list) {
						try {
							const res = await fetch(base + '/upload?name=' + encodeURIComponent(f.name), {
								method: 'POST',
								headers: { 'Content-Type': 'application/octet-stream' },
								body: f,
							});
							let payload = null;
							try { payload = await res.json(); } catch (e) {}
							if (!res.ok || !payload || !payload.ok) {
								throw new Error((payload && payload.error) || ('HTTP ' + res.status));
							}
							got.push(payload.path);
						} catch (e) {
							failed.push(f.name + ': ' + (e && e.message ? e.message : e));
						}
					}
					if (got.length) {
						setFiles(function (cur) {
							return (cur ? cur.replace(/\s*$/, '\n') : '') + got.join('\n');
						});
					}
					setErr(failed.length
						? ('部分上传失败 → ' + failed.join('；') + (got.length ? '（成功的已填入）' : ''))
						: '');
				};

				const onDrop = function (ev) {
					ev.preventDefault();
					ev.stopPropagation();
					if (ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files.length) {
						absorbFiles(ev.dataTransfer.files);
					}
				};

				const onDragOver = function (ev) {
					ev.preventDefault();
					ev.stopPropagation();
					try { ev.dataTransfer.dropEffect = 'copy'; } catch (e) {}
				};

				const submit = function () {
					try {
						if (!target.trim()) { setErr('先写目标：哪门课 / 第几章（或“整门课”）'); return; }
						const hr = Number(hours);
						if (!isFinite(hr) || hr <= 0) { setErr('期望用时要填正数（小时），例如 5'); return; }
						let dialog = null;
						let sessionId = null;
						try {
							dialog = ctx.get('conversation');
							sessionId = ctx.sessions.list.getSnapshot().current;
						} catch (e) { /* 新会话可能还没有 current */ }
						const mediaLabel = media === 'core' ? 'core（默认，只嵌关键页）'
							: media === 'embed' ? 'embed（全嵌，体积最大）'
							: 'link（不嵌图，最小，整门课用）';
						const allExtras = extras.slice();
						if (other.trim()) allExtras.push(other.trim());
						const lines = [
							'整理 ' + target.trim() + '，预计复习 ' + hr + ' 小时。',
							files.trim() ? '资料：\n' + files.trim() : '资料：见本会话附件 / 工作区（先用 ingest 清点）。',
							allExtras.length ? '附加要求：' + allExtras.join('、') : '',
							'索引体积：--media ' + media + '（' + mediaLabel + '）；产物要 PDF，不要 HTML。',
							'请按 exam-review-pack 流程执行：先 ingest 清点资料 → budget(' + hr + ') 定预算 → 抽点定级写 01–05 → build_pack(media="' + media + '") 过质量门。',
						].filter(Boolean);
						const text = lines.join('\n\n');
						if (dialog && sessionId && typeof dialog.input?.for === 'function') {
							try {
								dialog.input.for(ctx.sessions.scope(sessionId)).setDraft(text);
								props.onClose();
								return;
							} catch (e) { /* 落到下面的兜底 */ }
						}
						// 新会话没有 session id 时的兜底：直接写进页面上真正的输入框并触发 input 事件
						const wrote = (function () {
							try {
								const mine = cardRef.current;
								const areas = Array.prototype.slice.call(document.querySelectorAll('textarea, [contenteditable="true"]'));
								for (let i = 0; i < areas.length; i++) {
									const el = areas[i];
									if (mine && mine.contains(el)) continue;
									if (el.offsetParent === null) continue;
									if (el.tagName === 'TEXTAREA') {
										const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
										setter.call(el, text);
									} else {
										el.focus();
										document.execCommand && document.execCommand('selectAll', false, null);
										el.textContent = text;
									}
									el.dispatchEvent(new Event('input', { bubbles: true }));
									el.dispatchEvent(new Event('change', { bubbles: true }));
									el.focus();
									return true;
								}
							} catch (e) { /* 落回复制框 */ }
							return false;
						})();
						if (wrote) { props.onClose(); return; }
						setFallback(text);
						setErr('没能自动写进输入框，请复制下面这段粘贴发送：');
					} catch (e) {
						setErr(String(e && e.message ? e.message : e));
					}
				};

				return h('div', {
					style: S.backdrop,
					onClick: function (ev) { if (ev.target === ev.currentTarget) props.onClose(); },
				},
					h('div', { style: S.card, ref: cardRef, onDrop: onDrop, onDragOver: onDragOver },
						h('h3', { style: S.h }, '批量导入 · 生成整理任务'),
						h('p', { style: S.sub }, '填完点「写入输入框」，不会自动发送；你可以再改措辞后自己发送。'),

						h('label', { style: S.label }, '1. 目标（课程 / 章节）'),
						h('input', {
							style: S.input, value: target,
							placeholder: '例：金属相变 第4章 马氏体转变',
							onChange: function (e) { setTarget(e.target.value); },
						}),

						h('label', { style: S.label }, '2. 期望复习用时（小时）'),
						h('input', {
							style: S.input, value: hours, inputMode: 'decimal',
							placeholder: '例：5',
							onChange: function (e) { setHours(e.target.value); },
						}),

						h('label', { style: S.label }, '3. 资料'),
						h('div', { style: S.row },
							h('button', {
								type: 'button', style: S.ghost,
								onClick: function () { document.getElementById('erp-file').click(); },
							}, '选择文件…'),
							h('input', {
								id: 'erp-file', type: 'file', multiple: true,
								style: { display: 'none' }, onChange: pickFiles,
							}),
							h('span', { style: S.help }, dragging ? '松手即可上传 ✓' : '')
						),
						h('textarea', {
							style: S.area, value: files, onDrop: onDrop, onDragOver: onDragOver,
							placeholder: '一行一个路径；留空则让 AI 用 ingest 自己找。\nE:\\资料备份\\专业课\\金属相变\\《相变导论》第4章 马氏体转变.pptx',
							onChange: function (e) { setFiles(e.target.value); },
						}),

						h('label', { style: S.label }, '4. 附加要求（可多选，也可自己写）'),
						h('div', { style: S.row },
							EXTRAS.map(function (name) {
								const on = extras.indexOf(name) >= 0;
								return h('button', {
									type: 'button', key: name, style: S.chip(on),
									onClick: function () { toggle(name); },
								}, name);
							})
						),
						h('input', {
							style: Object.assign({}, S.input, { marginTop: '6px' }), value: other,
							placeholder: '其他要求（可留空），例：第 3 节不考、要中英术语对照',
							onChange: function (e) { setOther(e.target.value); },
						}),

						h('label', { style: S.label }, '5. 索引体积（PDF 里嵌不嵌课件图）'),
						h('div', { style: S.row },
							MEDIA.map(function (m) {
								const on = media === m[0];
								return h('button', {
									type: 'button', key: m[0], style: S.radio(on),
									onClick: function () { setMedia(m[0]); },
								},
									h('div', { style: { fontWeight: 600 } }, m[1]),
									h('div', { style: { fontSize: '11.5px', color: C.muted } }, m[2])
								);
							})
						),

						err ? h('div', { style: S.err }, err) : null,

						fallback ? h('div', null,
							h('textarea', {
								style: Object.assign({}, S.area, { minHeight: '120px', marginTop: '8px' }),
								readOnly: true, value: fallback,
							}),
							h('div', { style: S.row },
								h('button', {
									type: 'button', style: S.primary,
									onClick: function () {
										try {
											navigator.clipboard.writeText(fallback);
											setErr('已复制到剪贴板');
										} catch (e) { setErr('复制失败，请手动全选'); }
									},
								}, '复制这段'),
							)
						) : null,

						h('div', { style: S.foot },
							h('button', { type: 'button', style: S.ghost, onClick: props.onClose }, '取消'),
							h('button', { type: 'button', style: S.primary, onClick: submit }, '写入输入框')
						)
					)
				);
			}

			function mount(slotName, id, order) {
				try {
					ctx.slots.inject(slotName, function () {
						return ctx.slots.register({ name: slotName, id: id, order: order }, BatchImportButton);
					});
				} catch (e) { /* 该 slot 不存在时忽略 */ }
			}

			mount('conversation.composer.dock', 'exam-review-pack-import', 40);
			mount('conversation.hero.options', 'exam-review-pack-import-hero', 40);
			mount('conversation.session.header.actions', 'exam-review-pack-import-h', 40);
		}

		return { inject: inject, apply: apply };
	},
});

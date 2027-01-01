// AUTO-GENERATED FILE — DO NOT EDIT DIRECTLY.
import{a as qo,d as Bo}from"./latter-studio-chunk-chunk-L236BYKW.js";import{a as it,b as ee,c as It,d as Rt}from"./latter-studio-chunk-chunk-EUQ2S3KQ.js";import{A as xo,B as ot,C as Mo,D as To,E as at,F as Co,G as Ct,H as Eo,I as ze,J as Po,K as Io,L as Ro,M as Et,N as zo,O as Do,Q as Se,Y as Ho,Z as Oo,a as go,b as mo,c as bo,d as ho,e as vo,g as Ze,h as me,i as Re,j as Qe,k as fo,l as _o,m as yo,n as Je,o as Le,p as et,q as xt,r as Mt,t as Ae,u as $o,v as wo,w as Tt,x as tt,y as ko,z as So}from"./latter-studio-chunk-chunk-CDVJJZIH.js";import{$ as ke,$a as co,Ca as R,Cb as Lo,Db as Ao,Fb as De,Gb as Pt,Hb as be,Ia as kt,La as St,M as Ge,Ma as io,Mb as Uo,N as Xt,Na as no,O as r,Oa as lo,Q as _,U as C,V as H,Va as ro,W as je,Y as ce,Z as Vt,Za as Xe,_ as Zt,a as ge,ab as so,b as K,bb as po,ca as Qt,cb as se,db as ae,e as ft,fa as Jt,g as Kt,gb as W,h as Gt,ha as Ye,i as jt,ia as eo,j as Yt,ja as to,jb as uo,k as _t,ka as oo,kb as Ve,l as yt,la as ao,o as $t,pa as wt}from"./latter-studio-chunk-chunk-2YOGMHZW.js";var nt=Xt`dialog.studio-dialog{inline-size:min(460px,calc(100vw - 32px));max-block-size:calc(100dvh - 32px);padding:var(--studio-space-5);border:none;border-radius:var(--studio-radius-dialog);background:var(--studio-surface);color:var(--studio-text);box-shadow:var(--studio-overlay-shadow);overflow-y:auto;overscroll-behavior:contain;scrollbar-gutter:stable}dialog.studio-dialog::backdrop{background:var(--studio-scrim)}dialog.studio-dialog.confirm-dialog{inline-size:min(480px,calc(100vw - 32px))}dialog.studio-dialog.shortcut-dialog{inline-size:min(560px,calc(100vw - 32px))}dialog.studio-dialog.grid-editor-dialog{inline-size:var(--studio-grid-dialog-width)}dialog.studio-dialog.photo-dialog{inline-size:min(680px,calc(100vw - 32px))}dialog.studio-dialog .sr-only{inset-block-start:0;inset-inline-start:0;pointer-events:none}.dialog-body{display:flex;flex-direction:column;gap:var(--studio-space-3);container-type:inline-size;overscroll-behavior:contain}.dialog-header-row{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.dialog-title{font-size:var(--studio-font-card-title);font-weight:var(--studio-weight-regular);line-height:var(--studio-line-height-condensed);text-wrap:balance}.dialog-text{color:var(--studio-text-secondary)}.dialog-actions{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:var(--studio-space-2);margin-block-start:var(--studio-space-2)}.dialog-actions.with-secondary{justify-content:space-between}.dialog-actions-end{display:inline-flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2);margin-inline-start:auto}.crop-dropzone{inline-size:100%;font:inherit;color:inherit;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:var(--studio-space-2);padding:var(--studio-space-5);border:2px dashed var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);text-align:center;cursor:pointer;transition:border-color .15s ease,background-color .15s ease}.crop-dropzone.dragging,.crop-dropzone:hover{border-color:var(--studio-primary);background:var(--studio-dropzone-bg)}.crop-stage-wrap{display:flex;flex-direction:column;align-items:center;gap:var(--studio-space-2);padding:var(--studio-space-3);border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-surface-alt)}.crop-canvas{max-inline-size:100%;block-size:auto;border-radius:var(--studio-radius-control);border:1px solid var(--studio-divider);background:var(--studio-media-bg);cursor:grab;touch-action:none;display:block}.crop-canvas.dragging{cursor:grabbing}.crop-canvas:focus-visible{outline:var(--studio-focus-ring-width) solid var(--studio-primary-text);outline-offset:var(--studio-focus-ring-offset)}.crop-canvas.round{border-radius:50%}.crop-controls-row{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-3);inline-size:100%}.crop-zoom-control{display:flex;align-items:center;gap:var(--studio-space-2);flex:1 1 200px}.crop-zoom-control input[type=range]{flex:1;min-inline-size:120px}.crop-filmstrip{display:flex;align-items:center;gap:var(--studio-space-2);overflow-x:auto;overscroll-behavior-inline:contain;padding-block:var(--studio-space-1);inline-size:100%}.crop-filmstrip-item{position:relative;display:flex;flex-direction:column;align-items:center;gap:var(--studio-space-1);padding:var(--studio-space-1);border:2px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);cursor:pointer;flex-shrink:0}.crop-filmstrip-item.active{border-color:var(--studio-primary);background:var(--studio-primary-tint)}.crop-filmstrip-btn{padding:0;border:none;background:transparent;border-radius:var(--studio-radius-control);cursor:pointer;line-height:0}.crop-filmstrip-btn:focus-visible{outline:var(--studio-focus-ring-width) solid var(--studio-primary-text);outline-offset:var(--studio-focus-ring-offset)}.crop-filmstrip-thumb{inline-size:var(--studio-filmstrip-thumb-size);block-size:var(--studio-filmstrip-thumb-size);object-fit:cover;border-radius:var(--studio-radius-field);background:var(--studio-media-bg);display:block}.crop-filmstrip-remove{position:absolute;inset-block-start:-6px;inset-inline-end:-6px;min-inline-size:var(--studio-control-height-compact);min-block-size:var(--studio-control-height-compact);border-radius:var(--studio-radius-pill);border:1px solid var(--studio-divider);background:var(--studio-surface);color:var(--studio-text);display:inline-flex;align-items:center;justify-content:center;cursor:pointer;padding:0;font-size:var(--studio-font-caption)}.crop-filmstrip-remove:hover{background:var(--studio-danger-tonal-bg);color:var(--studio-danger-tonal-text);border-color:var(--studio-error)}.media-breadcrumbs{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-1);padding-block:var(--studio-space-1)}.media-folder-list{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:var(--studio-space-2)}.media-folder-btn{display:flex;align-items:center;gap:var(--studio-space-2);padding-block:var(--studio-space-2);padding-inline:var(--studio-space-3);border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);color:var(--studio-text);font:inherit;text-align:start;cursor:pointer;min-inline-size:0}.media-folder-btn:hover{border-color:var(--studio-primary);background:var(--studio-hover)}.media-folder-btn span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.media-scroll-area{max-block-size:var(--studio-media-scroll-max-h);overflow-y:auto;overscroll-behavior:contain;padding:var(--studio-space-1);display:flex;flex-direction:column;gap:var(--studio-space-3)}.photo-picker-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(128px,1fr));gap:var(--studio-space-2);max-block-size:var(--studio-photo-picker-max-h);overflow-y:auto;overscroll-behavior:contain;padding:var(--studio-space-1)}.photo-picker-item{position:relative;display:flex;flex-direction:column;align-items:center;gap:var(--studio-space-1);padding:var(--studio-space-2);border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);color:inherit;font:inherit;cursor:pointer;text-align:center}.photo-picker-item:hover{border-color:var(--studio-primary)}.photo-picker-item.selected{border-color:var(--studio-primary);background:var(--studio-primary-tint);box-shadow:var(--studio-photo-ring-selected)}.photo-picker-thumb{inline-size:var(--studio-photo-picker-thumb-size);block-size:var(--studio-photo-picker-thumb-size);object-fit:cover;border-radius:var(--studio-radius-control);border:1px solid var(--studio-divider);background:var(--studio-media-bg)}.photo-picker-thumb.circle{border-radius:50%}.photo-picker-name{font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);inline-size:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dock-row{display:flex;align-items:center;gap:var(--studio-space-2);padding-block:var(--studio-space-2);padding-inline:var(--studio-space-3);border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);flex-wrap:wrap}.dock-row .shortcut-item-info{flex:1 1 180px}.dock-row .shortcut-item-title,.dock-row .shortcut-item-meta{white-space:normal;overflow-wrap:anywhere}.dock-row.shortcut-item-locked{border-style:dashed;background:transparent}.dock-row.shortcut-item-locked .shortcut-icon-badge,.dock-row.shortcut-item-hidden .shortcut-icon-badge{background:var(--studio-surface-alt);color:var(--studio-text-secondary)}.shortcut-icon-badge{display:inline-flex;align-items:center;justify-content:center;inline-size:var(--studio-control-height-compact);block-size:var(--studio-control-height-compact);border-radius:var(--studio-radius-pill);border:1px solid var(--studio-badge-glass-border);background:var(--studio-badge-glass-bg);color:var(--studio-badge-glass-fg);flex-shrink:0;transition:background-color .15s ease,color .15s ease,border-color .15s ease}.shortcut-icon-badge.accent-primary{background:var(--studio-badge-glass-primary-bg);color:var(--studio-badge-glass-primary-fg);border-color:var(--studio-badge-glass-primary-border)}.shortcut-icon-badge.accent-gold{background:var(--studio-badge-glass-gold-bg);color:var(--studio-badge-glass-gold-fg);border-color:var(--studio-badge-glass-gold-border)}.shortcut-icon-badge.accent-green{background:var(--studio-badge-glass-green-bg);color:var(--studio-badge-glass-green-fg);border-color:var(--studio-badge-glass-green-border)}.shortcut-icon-badge.accent-red{background:var(--studio-badge-glass-red-bg);color:var(--studio-badge-glass-red-fg);border-color:var(--studio-badge-glass-red-border)}.shortcut-icon-badge.accent-orange{background:var(--studio-badge-glass-orange-bg);color:var(--studio-badge-glass-orange-fg);border-color:var(--studio-badge-glass-orange-border)}.shortcut-icon-badge.accent-custom{background:color-mix(in srgb,var(--tile-custom-accent) 18%,var(--studio-surface));color:var(--studio-text);border-color:color-mix(in srgb,var(--tile-custom-accent) 45%,transparent)}.shortcut-icon-badge.badge-inverted{background:var(--studio-badge-inv-bg);color:var(--studio-badge-inv-fg);border-color:transparent}.shortcut-icon-badge.badge-inverted.accent-primary{background:var(--studio-badge-inv-primary-bg);color:var(--studio-badge-inv-primary-fg);border-color:transparent}.shortcut-icon-badge.badge-inverted.accent-gold{background:var(--studio-badge-inv-gold-bg);color:var(--studio-badge-inv-gold-fg);border-color:transparent}.shortcut-icon-badge.badge-inverted.accent-green{background:var(--studio-badge-inv-green-bg);color:var(--studio-badge-inv-green-fg);border-color:transparent}.shortcut-icon-badge.badge-inverted.accent-red{background:var(--studio-badge-inv-red-bg);color:var(--studio-badge-inv-red-fg);border-color:transparent}.shortcut-icon-badge.badge-inverted.accent-orange{background:var(--studio-badge-inv-orange-bg);color:var(--studio-badge-inv-orange-fg);border-color:transparent}.shortcut-icon-badge.badge-inverted.accent-custom{background:var(--tile-custom-accent);color:var(--tile-custom-accent-fg);border-color:transparent}.shortcut-picker-bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.shortcut-picker-status{flex:1 1 200px;min-inline-size:0}.shortcut-style-filter{flex-shrink:0}.shortcut-badge-style{align-self:flex-start}.shortcut-accent-pills{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-1)}.accent-pill-btn{display:inline-flex;align-items:center;gap:var(--studio-space-1);min-block-size:var(--studio-control-height-compact);padding-block:0;padding-inline:var(--studio-space-2);border:1px solid var(--studio-divider);border-radius:var(--studio-radius-pill);background:var(--studio-input-bg);color:var(--studio-text);font:inherit;font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);cursor:pointer;transition:background-color .15s ease,border-color .15s ease,color .15s ease}.accent-pill-btn:hover{background:var(--studio-hover);border-color:var(--studio-primary)}.accent-pill-btn[aria-checked=true]{background:var(--studio-btn-tonal-bg);color:var(--studio-btn-tonal-text);border-color:var(--studio-primary);box-shadow:var(--studio-handoff-ring)}.accent-swatch-dot{inline-size:var(--studio-swatch-dot-size);block-size:var(--studio-swatch-dot-size);border-radius:var(--studio-radius-pill);border:1px solid transparent;flex-shrink:0}.accent-swatch-dot.swatch-default{background:var(--studio-badge-glass-bg);border-color:var(--studio-text-secondary)}.accent-swatch-dot.swatch-primary{background:var(--studio-accent-dot-primary)}.accent-swatch-dot.swatch-gold{background:var(--studio-accent-dot-gold)}.accent-swatch-dot.swatch-green{background:var(--studio-accent-dot-green)}.accent-swatch-dot.swatch-red{background:var(--studio-accent-dot-red)}.accent-swatch-dot.swatch-orange{background:var(--studio-accent-dot-orange)}.accent-swatch-dot.swatch-custom{background:var(--swatch-color);border-color:var(--studio-divider)}.shortcut-custom-accent-row{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2);margin-block-start:var(--studio-space-1)}.shortcut-custom-accent-row input[type=color]{inline-size:var(--studio-control-height-compact);block-size:var(--studio-control-height-compact);padding:0;border:var(--studio-grid-border-w) solid var(--studio-divider);border-radius:var(--studio-radius-control);background:none;cursor:pointer;flex-shrink:0}.shortcut-custom-accent-row input[type=text]{inline-size:var(--studio-color-hex-width);font-family:var(--studio-font-code);text-align:center}.shortcut-item-info{display:flex;flex-direction:column;gap:var(--studio-space-1);min-inline-size:0;flex:1}.shortcut-item-title{font-weight:var(--studio-weight-medium);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.shortcut-item-meta{font-size:var(--studio-font-secondary);color:var(--studio-text-secondary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.shortcut-toolbar{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2)}.shortcut-icon-row{display:flex;align-items:center;gap:var(--studio-space-2)}.shortcut-icon-row input[type=text]{flex:1;min-inline-size:0}.mdi-picker-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(40px,1fr));gap:var(--studio-space-1);max-block-size:var(--studio-mdi-grid-max-h);overflow-y:auto;overscroll-behavior:contain;padding:var(--studio-space-2);border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg)}.mdi-picker-btn{display:inline-flex;align-items:center;justify-content:center;min-block-size:var(--studio-control-height);border:1px solid transparent;border-radius:var(--studio-radius-control);background:transparent;color:var(--studio-text);cursor:pointer}.mdi-picker-btn:hover{background:var(--studio-hover)}.mdi-picker-btn.selected{background:var(--studio-chip-primary-bg);border-color:var(--studio-primary);color:var(--studio-chip-primary-text)}.color-wheel{display:flex;justify-content:center}.color-wheel canvas{border-radius:50%;cursor:crosshair;touch-action:none}.color-hex-row{display:flex;align-items:center;justify-content:center;gap:var(--studio-space-2)}.color-hex-row input[type=text]{inline-size:var(--studio-color-hex-width);font-family:var(--studio-font-code);text-align:center}.color-hex-row input[type=color]{inline-size:var(--studio-control-height);block-size:var(--studio-control-height);padding:0;border:1px solid var(--studio-divider);border-radius:var(--studio-radius-control);background:none;cursor:pointer}.pinned-grid-editor{display:flex;flex-direction:column;gap:var(--studio-space-3)}.pinned-page-bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.pinned-page-tabs{display:flex;align-items:center;flex-wrap:nowrap;overflow-x:auto;scroll-padding-inline:var(--studio-space-1);gap:var(--studio-space-1);min-inline-size:0;flex:1 1 auto}.pinned-page-tab{min-block-size:var(--studio-control-height-compact);padding-block:0;padding-inline:var(--studio-space-3);border:var(--studio-grid-border-w) solid var(--studio-divider);border-radius:var(--studio-radius-pill);background:var(--studio-input-bg);color:var(--studio-text-secondary);font:inherit;font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);cursor:pointer;transition:background-color .15s ease,color .15s ease,border-color .15s ease}.pinned-page-tab:hover{background:var(--studio-hover);color:var(--studio-text)}.pinned-page-tab.active,.pinned-page-tab[aria-selected=true]{background:var(--studio-btn-tonal-bg);color:var(--studio-btn-tonal-text);border-color:var(--studio-primary)}.pinned-page-tab.drop-target{background:var(--studio-primary-tint);color:var(--studio-primary-text);border-style:dashed;border-color:var(--studio-primary)}.pinned-page-order-btns{display:inline-flex;align-items:center;gap:var(--studio-space-1);flex-shrink:0}.pinned-page-order-btns button{padding-inline:var(--studio-space-2)}:host(:dir(rtl)) .pinned-page-order-btns ha-icon{transform:scaleX(-1)}.pinned-page-bar-end{display:inline-flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2);flex-shrink:0}.pinned-page-controls{display:flex;align-items:flex-end;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.pinned-page-title-field{flex:1 1 auto;min-inline-size:0}.pinned-reflow-banner{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.pinned-device-stage{display:flex;flex-direction:column;align-items:center;gap:var(--studio-space-2);inline-size:100%}.pinned-device-screen{position:relative;inline-size:min(100%,var(--screen-frame-w));aspect-ratio:var(--screen-w) / var(--screen-h);border:var(--studio-grid-bezel-w) solid var(--studio-grid-bezel-border);border-radius:var(--screen-radius);background:var(--studio-grid-screen-bg);box-shadow:var(--studio-grid-bezel-shadow);overflow:hidden;user-select:none;container-type:inline-size}.pinned-screen-chrome-header{position:absolute;inset-block-start:var(--screen-hdr-top);inset-inline:var(--grid-inset-x);display:flex;flex-direction:column;align-items:center;gap:var(--studio-space-1);pointer-events:none;z-index:1}.pinned-screen-title{max-inline-size:100%;font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);letter-spacing:.08em;text-transform:uppercase;color:var(--studio-text-secondary);line-height:var(--studio-line-height-condensed);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pinned-screen-pips{display:inline-flex;align-items:center;justify-content:center;gap:var(--studio-space-1)}.pinned-screen-pip{inline-size:var(--studio-grid-pip-size);block-size:var(--studio-grid-pip-size);border-radius:var(--studio-radius-pill);background:var(--studio-grid-pip-inactive)}.pinned-screen-pip.active{background:var(--studio-grid-pip-active)}.pinned-screen-home-bar{position:absolute;inset-block-end:var(--screen-home-bot);inset-inline:0;margin-inline:auto;inline-size:var(--studio-grid-home-bar-w);block-size:var(--studio-grid-home-bar-h);border-radius:var(--studio-radius-pill);background:var(--studio-text-disabled);opacity:.65;pointer-events:none;z-index:1}.pinned-screen-caption{font-size:var(--studio-font-caption);color:var(--studio-text-secondary);text-align:center}.pinned-grid-canvas{position:absolute;inset-block-start:var(--grid-inset-top);inset-block-end:var(--grid-inset-bot);inset-inline:var(--grid-inset-x);display:grid;grid-template-columns:repeat(var(--grid-cols, 2),minmax(0,1fr));grid-template-rows:repeat(var(--grid-rows, 3),minmax(0,1fr));gap:var(--studio-grid-tile-gap);user-select:none}.pinned-grid-slot-guide{grid-column:var(--grid-col) / span 1;grid-row:var(--grid-row) / span 1;border:var(--studio-grid-border-w) dashed var(--studio-divider);border-radius:var(--studio-radius-control);background:transparent;pointer-events:none;z-index:1}.pinned-grid-empty-cell{grid-column:var(--grid-col) / span 1;grid-row:var(--grid-row) / span 1;z-index:2;display:inline-flex;align-items:center;justify-content:center;min-inline-size:0;min-block-size:0;padding:var(--studio-space-1);border:var(--studio-grid-border-w) dashed var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);color:var(--studio-text-secondary);cursor:pointer;transition:border-color .15s ease,background-color .15s ease,color .15s ease}.pinned-grid-empty-cell:hover:not(:disabled){border-color:var(--studio-primary);background:var(--studio-grid-empty-hover-bg);color:var(--studio-primary-text)}.pinned-grid-empty-cell:disabled{opacity:.4;cursor:not-allowed}.pinned-grid-tile{grid-column:var(--grid-col) / span var(--grid-w, 1);grid-row:var(--grid-row) / span var(--grid-h, 1);z-index:3;position:relative;display:flex;flex-direction:column;justify-content:center;min-inline-size:0;min-block-size:0;padding:var(--studio-space-2);border:var(--studio-grid-border-w) solid var(--studio-badge-glass-border);border-radius:var(--studio-radius-control);background:var(--studio-surface);color:var(--studio-text);cursor:grab;touch-action:none;overflow:hidden;transition:border-color .15s ease,opacity .15s ease,background-color .15s ease}.pinned-grid-tile:hover,.pinned-grid-tile:focus-visible{border-color:var(--studio-primary)}.pinned-grid-tile.is-selected{border-color:var(--studio-primary-text);box-shadow:var(--studio-tile-selected-shadow);z-index:4}.pinned-grid-tile.is-dragging{opacity:.65;cursor:grabbing;z-index:5;transform:translate3d(var(--drag-x, 0px),var(--drag-y, 0px),0);will-change:transform;transition:none}.pinned-grid-tile.tile-accent-primary{border-color:var(--studio-badge-glass-primary-border)}.pinned-grid-tile.tile-accent-gold{border-color:var(--studio-badge-glass-gold-border)}.pinned-grid-tile.tile-accent-green{border-color:var(--studio-badge-glass-green-border)}.pinned-grid-tile.tile-accent-red{border-color:var(--studio-badge-glass-red-border)}.pinned-grid-tile.tile-accent-orange{border-color:var(--studio-badge-glass-orange-border)}.pinned-grid-tile.tile-accent-custom{background:color-mix(in srgb,var(--tile-custom-accent) 18%,var(--studio-surface));border-color:color-mix(in srgb,var(--tile-custom-accent) 45%,transparent)}.pinned-grid-tile.tile-accent-custom .pinned-tile-sub{color:var(--studio-text)}.pinned-grid-tile.tile-inverted{background:var(--studio-badge-inv-bg);color:var(--studio-badge-inv-fg);border-color:transparent}.pinned-grid-tile.tile-inverted.tile-accent-primary{background:var(--studio-badge-inv-primary-bg);color:var(--studio-badge-inv-primary-fg)}.pinned-grid-tile.tile-inverted.tile-accent-gold{background:var(--studio-badge-inv-gold-bg);color:var(--studio-badge-inv-gold-fg)}.pinned-grid-tile.tile-inverted.tile-accent-green{background:var(--studio-badge-inv-green-bg);color:var(--studio-badge-inv-green-fg)}.pinned-grid-tile.tile-inverted.tile-accent-red{background:var(--studio-badge-inv-red-bg);color:var(--studio-badge-inv-red-fg)}.pinned-grid-tile.tile-inverted.tile-accent-orange{background:var(--studio-badge-inv-orange-bg);color:var(--studio-badge-inv-orange-fg)}.pinned-grid-tile.tile-inverted.tile-accent-custom{background:var(--tile-custom-accent);color:var(--tile-custom-accent-fg);border-color:transparent}.pinned-grid-tile.tile-inverted .pinned-tile-sub,.pinned-grid-tile.tile-inverted.tile-accent-custom .pinned-tile-sub{color:inherit}.pinned-tile-top-bar{position:absolute;inset-block-start:var(--studio-space-1);inset-inline:var(--studio-space-1);display:flex;align-items:center;justify-content:space-between;gap:var(--studio-space-1);pointer-events:none}.pinned-tile-meta-badges{display:inline-flex;align-items:center;gap:var(--studio-space-1)}.pinned-tile-span-badge{display:inline-flex;align-items:center;padding-block:0;padding-inline:var(--studio-space-1);border-radius:var(--studio-radius-field);background:var(--studio-chip-primary-bg);color:var(--studio-chip-primary-text);font-size:var(--studio-font-caption);font-weight:var(--studio-weight-medium);line-height:var(--studio-line-height)}.pinned-tile-confirm-badge{display:inline-flex;align-items:center;justify-content:center;color:currentColor;opacity:.85}.pinned-tile-actions{display:inline-flex;align-items:center;gap:var(--studio-space-1);pointer-events:auto;opacity:0;transition:opacity .15s ease}.pinned-grid-tile:hover .pinned-tile-actions,.pinned-grid-tile:focus-within .pinned-tile-actions,.pinned-grid-tile:focus-visible .pinned-tile-actions{opacity:1}@media(hover:none){.pinned-tile-actions{opacity:1}}@media(pointer:coarse),(max-width:640px){.pinned-grid-tile .pinned-tile-actions,.pinned-grid-tile .pinned-tile-resize-handle{display:none}}.pinned-selection-toolbar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2);inline-size:100%;padding-block:var(--studio-space-2);padding-inline:var(--studio-space-3);border:var(--studio-grid-border-w) solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-surface-alt);color:var(--studio-text)}.pinned-selection-summary{display:flex;align-items:center;gap:var(--studio-space-2);min-inline-size:0;flex:1 1 var(--studio-field-width-compact);font-size:var(--studio-font-secondary);font-weight:var(--studio-weight-medium);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pinned-selection-actions{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2)}.pinned-selection-toolbar button,.pinned-selection-toolbar select{min-block-size:var(--studio-control-height-compact)}@media(pointer:coarse){.pinned-selection-toolbar button,.pinned-selection-toolbar select{min-inline-size:var(--studio-control-height);min-block-size:var(--studio-control-height)}}.pinned-tile-action-btn{display:inline-flex;align-items:center;justify-content:center;inline-size:var(--studio-grid-tile-action-size);block-size:var(--studio-grid-tile-action-size);padding:0;border:var(--studio-grid-border-w) solid var(--studio-divider);border-radius:var(--studio-radius-pill);background:var(--studio-surface);color:var(--studio-text);cursor:pointer}.pinned-tile-action-btn:hover{background:var(--studio-btn-tonal-bg);color:var(--studio-btn-tonal-text);border-color:var(--studio-primary)}.pinned-tile-action-btn.danger:hover{background:var(--studio-danger-tonal-bg);color:var(--studio-danger-tonal-text);border-color:var(--studio-error)}.pinned-tile-content{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:var(--studio-space-1);text-align:center;min-inline-size:0;padding-block-start:var(--studio-space-1)}.pinned-tile-text-stack{display:flex;flex-direction:column;min-inline-size:0;gap:0}.pinned-grid-tile.tile-layout-wide .pinned-tile-content{flex-direction:row;justify-content:flex-start;text-align:start;gap:var(--studio-space-2);padding-inline:var(--studio-space-1);padding-block-start:0}.pinned-grid-tile.tile-layout-hero .shortcut-icon-badge{inline-size:var(--studio-grid-tile-badge-hero);block-size:var(--studio-grid-tile-badge-hero)}.pinned-grid-tile.tile-layout-hero .pinned-tile-label{font-size:var(--studio-font-body)}.pinned-tile-label{max-inline-size:100%;font-size:var(--studio-font-secondary);font-weight:var(--studio-weight-medium);line-height:var(--studio-line-height-condensed);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pinned-tile-sub{max-inline-size:100%;font-size:var(--studio-font-caption);color:var(--studio-text-secondary);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}@container (max-width: 340px){.pinned-grid-tile{padding:var(--studio-space-1)}.pinned-grid-tile .shortcut-icon-badge{inline-size:var(--studio-grid-tile-badge-compact);block-size:var(--studio-grid-tile-badge-compact)}.pinned-grid-tile.tile-layout-hero .shortcut-icon-badge{inline-size:var(--studio-control-height-compact);block-size:var(--studio-control-height-compact)}.pinned-tile-label{font-size:var(--studio-font-caption)}}.pinned-tile-resize-handle{position:absolute;inset-block-end:0;inset-inline-end:0;display:inline-flex;align-items:flex-end;justify-content:flex-end;inline-size:var(--studio-grid-resize-size);block-size:var(--studio-grid-resize-size);padding:var(--studio-space-1);border:none;border-radius:var(--studio-radius-field);background:transparent;color:currentColor;cursor:nwse-resize;touch-action:none;opacity:.55;transition:opacity .15s ease}.pinned-tile-resize-handle:after{content:"";inline-size:var(--studio-grid-resize-grip);block-size:var(--studio-grid-resize-grip);border-inline-end:var(--studio-grid-border-strong-w) solid currentColor;border-block-end:var(--studio-grid-border-strong-w) solid currentColor;border-end-end-radius:var(--studio-radius-field)}:host(:dir(rtl)) .pinned-tile-resize-handle{cursor:nesw-resize}.pinned-grid-tile:hover .pinned-tile-resize-handle,.pinned-grid-tile:focus-within .pinned-tile-resize-handle,.pinned-tile-resize-handle:focus-visible{opacity:1}.pinned-grid-ghost{grid-column:var(--grid-col) / span var(--grid-w, 1);grid-row:var(--grid-row) / span var(--grid-h, 1);z-index:4;border-radius:var(--studio-radius-control);pointer-events:none}.pinned-grid-ghost.valid{border:var(--studio-grid-border-strong-w) dashed var(--studio-grid-ghost-valid-border);background:var(--studio-grid-ghost-valid-bg)}.pinned-grid-ghost.invalid{border:var(--studio-grid-border-strong-w) dashed var(--studio-grid-ghost-invalid-border);background:var(--studio-grid-ghost-invalid-bg)}.pinned-copy-bar{display:flex;align-items:center;flex-wrap:wrap;gap:var(--studio-space-2);padding-block-start:var(--studio-space-2);border-block-start:var(--studio-grid-border-w) solid var(--studio-divider)}.pinned-copy-label{font-size:var(--studio-font-secondary);font-weight:var(--studio-weight-medium);color:var(--studio-text-secondary)}.pinned-copy-bar select{flex:1 1 auto;min-inline-size:var(--studio-field-width-compact)}.pinned-grid-footer{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:var(--studio-space-2)}.pinned-grid-count{font-size:var(--studio-font-secondary);color:var(--studio-text-secondary)}.shortcut-tile-layout{display:flex;flex-direction:column;gap:var(--studio-space-2);padding-block-start:var(--studio-space-2);border-block-start:var(--studio-grid-border-w) solid var(--studio-divider)}.shortcut-tile-layout-row{display:flex;align-items:flex-start;flex-wrap:wrap;gap:var(--studio-space-4)}.shortcut-span-field{flex:0 0 auto}.shortcut-span-header{display:flex;align-items:center;justify-content:space-between;gap:var(--studio-space-2)}.shortcut-page-field{flex:1 1 auto;min-inline-size:0}.span-matrix{display:grid;grid-template-columns:repeat(var(--grid-cols, 2),var(--studio-span-cell-size));grid-template-rows:repeat(var(--grid-rows, 3),var(--studio-span-cell-size));gap:var(--studio-space-1);padding:var(--studio-space-1);border:var(--studio-grid-border-w) solid var(--studio-divider);border-radius:var(--studio-radius-control);background:var(--studio-input-bg);inline-size:max-content}.span-matrix-cell{inline-size:var(--studio-span-cell-size);block-size:var(--studio-span-cell-size);padding:0;border:var(--studio-grid-border-w) solid var(--studio-divider);border-radius:var(--studio-span-cell-radius);background:var(--studio-surface);cursor:pointer;transition:background-color .12s ease,border-color .12s ease}.span-matrix-cell.hovered,.span-matrix-cell.is-preview,.span-cell.is-preview{background:var(--studio-primary-tint);border-color:var(--studio-primary)}.span-matrix-cell.selected{background:var(--studio-btn-tonal-bg);border-color:var(--studio-primary)}.span-matrix-cell.would-reflow{border-style:dashed;border-color:var(--studio-warning)}`;var _a=6,ie=new WeakMap,Lt=new WeakMap,Wo=new WeakMap,X=(e,t,o)=>Math.max(t,Math.min(o,e)),lt=e=>!!e&&typeof getComputedStyle=="function"&&getComputedStyle(e).direction==="rtl",ya=()=>typeof globalThis.matchMedia=="function"&&globalThis.matchMedia("(pointer: coarse), (max-width: 640px)").matches;function $a(e,t,o){return o||t.targetCol!==e.targetCol||t.targetRow!==e.targetRow||t.valid!==e.valid}function ne(e){let t=ie.get(e)??null;if(!t)return e.cancelTransientTimer("pinned_grid_drag"),null;ie.delete(e),e.cancelTransientTimer("pinned_grid_drag"),t.onEscapeKey&&typeof globalThis.removeEventListener=="function"&&globalThis.removeEventListener("keydown",t.onEscapeKey,!0),t.onEscapeKey=null,t.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId),t.rafId=null;let o=t.dragEl;if(o){try{typeof o.hasPointerCapture=="function"&&o.hasPointerCapture(t.pointerId)&&o.releasePointerCapture(t.pointerId)}catch{}o.style&&(o.style.setProperty("--drag-x","0px"),o.style.setProperty("--drag-y","0px"))}return t.dragEl=null,t}function Fo(e,t,o,n,i,d,f,h=0,c=0,u=[]){ne(e);try{d.setPointerCapture(o.pointerId)}catch{}let v={mode:t,pointerId:o.pointerId,itemIndex:n.index,page:i,startX:o.clientX,startY:o.clientY,originCol:n.col,originRow:n.row,colSpan:n.colSpan,rowSpan:n.rowSpan,grabOffsetCols:h,grabOffsetRows:c,targetCol:n.col,targetRow:n.row,targetColSpan:n.colSpan,targetRowSpan:n.rowSpan,dropTargetPage:null,valid:!0,active:t==="resize",dragEl:d,canvasRect:f?f.getBoundingClientRect():null,isRtl:lt(f),pageTabRects:u,rafId:null,pendingDx:0,pendingDy:0,pendingClientX:o.clientX,pendingClientY:o.clientY};if(typeof globalThis.addEventListener=="function"){let p=l=>{l.key!=="Escape"||!ie.has(e)||(l.preventDefault(),l.stopPropagation(),ne(e),e.host.requestUpdate())};v.onEscapeKey=p,globalThis.addEventListener("keydown",p,!0)}ie.set(e,v),e.registerTransientTimer("pinned_grid_drag",()=>ne(e))}function wa(e,t){let o=e.hass?.states?.[t];if(!o)return"";let n=String(o.state||"").trim().toLowerCase();if(!n||n==="unknown"||n==="unavailable")return"";let i=Ge(e.hass,t);return i&&i!=="\u2014"?i:""}function No(e,t,o,n){if(t.kind==="route"){let h=go.get(t.target);return{displayTitle:t.label||h?.label||t.target,shortMeta:h?.group||t.target,liveValue:"",iconSlug:t.icon||at[t.target]||"mdi:apps"}}if(t.kind==="page"){let h=Number(t.target),c=Number.isInteger(h)&&h>=0?h+1:1,u=Number.isInteger(h)&&h>=0&&n[String(h)]||"";return{displayTitle:t.label||u||e.t("dialogs.pinned_page_slot",{page:c}),shortMeta:u?e.t("dialogs.sc_page_jump_titled_meta",{page:c,title:u}):e.t("dialogs.sc_page_jump_meta",{page:c}),liveValue:"",iconSlug:t.icon||"mdi:folder-open"}}let i=o.get(t.target),d=To(t.target.split(".",1)[0]||"",t.action,h=>e.t(h)),f=wa(e,t.target);return{displayTitle:t.label||i?.name||t.target,shortMeta:f||d,liveValue:f,iconSlug:t.icon||i?.icon||"mdi:flash"}}function ka(e){let t=["pinned-grid-tile"];return e.colSpan>=2&&e.rowSpan>=2?t.push("tile-layout-hero"):e.colSpan>=2&&e.rowSpan===1&&t.push("tile-layout-wide"),e.item.badge_style==="inverted"&&t.push("tile-inverted"),e.item.accent&&t.push(Re(e.item.accent)?"tile-accent-custom":`tile-accent-${e.item.accent}`),t.join(" ")}function At(e,t,o,n,i,d){if(!o||o.width<=0||o.height<=0)return{col:0,row:0};let f=n?(o.right-e)/o.width:(e-o.left)/o.width,h=(t-o.top)/o.height;return{col:X(Math.floor(f*i),0,i-1),row:X(Math.floor(h*d),0,d-1)}}function Sa(e){if(!e)return[];let t=[];for(let o of e.querySelectorAll(".pinned-page-tab[data-pinned-page-index]")){let n=Number(o.getAttribute("data-pinned-page-index"));Number.isInteger(n)&&n>=0&&t.push({page:n,rect:o.getBoundingClientRect()})}return t}function Ko(e,t){let o=typeof e.getRootNode=="function"?e.getRootNode():document;typeof requestAnimationFrame=="function"&&requestAnimationFrame(()=>{!o||typeof o.querySelector!="function"||o.querySelector(`[data-pinned-tile-key="${CSS.escape(t)}"]`)?.focus({preventScroll:!0})})}function xa(e){let t=e.state,o=e.can("devices.write"),n=_o(t?.capabilities),{cols:i,rows:d,isRound:f}=n,h=ro(e.entity.getPref("home_screen_enabled")?.value??t?.config?.home_screen_enabled,!0),c=e.entity.getPinnedItems(),u=e.entity.getPinnedPageTitles(),v=Je(c,i,d),p=ze(c,i,d,e.pinnedExtraPages,u),l=X(e.pinnedActivePage,0,p-1);l!==e.pinnedActivePage&&(e.pinnedActivePage=l);let m=v.tiles.filter(a=>a.page===l),S=new Set;for(let a of m)for(let g=a.row;g<a.row+a.rowSpan;g+=1)for(let $=a.col;$<a.col+a.colSpan;$+=1)S.add(g*i+$);let y=u[String(l)]||"",b=a=>u[String(a)]||e.t("dialogs.pinned_page_slot",{page:a+1}),M=b(l),q=mo(t?.catalog?.shortcut_entities),L=ie.get(e)??null,j=L&&L.active&&L.page===l&&L.dropTargetPage===null?L:null,P=(t?.system_devices||[]).filter(a=>a.kind==="device"&&a.subentry_id!==e.activeSubentryId),F=P.find(a=>a.pinned_count===void 0||a.pinned_count>0)?.subentry_id||P[0]?.subentry_id||"",Q=P.some(a=>a.subentry_id===e.pinnedCopySourceSubentryId)?e.pinnedCopySourceSubentryId:F,_e=P.find(a=>a.subentry_id===Q),ye=typeof _e?.pinned_count=="number"&&_e.pinned_count===0,k=e.pinnedSelectedIndex!==null?m.find(a=>a.index===e.pinnedSelectedIndex)??null:null,Y=new Map,D=c.map(a=>{let g=`${a.kind}|${a.target}|${a.action}`,$=(Y.get(g)||0)+1;return Y.set(g,$),$===1?g:`${g}#${$}`}),$e=a=>{if(!o)return;let g=P.find($=>$.subentry_id===a);if(!(!g||typeof g.pinned_count=="number"&&g.pinned_count===0)){if(c.length===0){e.entity.copyPinnedFromDevice(a);return}e.openConfirm({kind:"copy_pinned_from_device",title:e.t("confirm.copy_pinned.title",{device:g.title}),consequence:c.length===1?e.t("confirm.copy_pinned.body_one",{device:g.title}):e.t("confirm.copy_pinned.body_many",{device:g.title,count:R(c.length,e.hass,0)}),confirmLabel:e.t("confirm.copy_pinned.confirm"),danger:!0,onConfirm:async()=>{await e.entity.copyPinnedFromDevice(a)}})}},Me=(a,g)=>{ne(e),e.pinnedSelectedIndex=null,e.pinnedActivePage=X(a,0,p-1),e.host.requestUpdate(),g&&requestAnimationFrame(()=>g.focus())},te=a=>{if(!o)return;let g=yo(a.value);if(a.value=g,g===(u[String(l)]||""))return;let $={...u};g?$[String(l)]=g:delete $[String(l)],e.entity.savePinnedPageTitles($)},Te=()=>{if(!o||p<=1)return;let a=m.length;if(a===0){e.entity.deletePinnedPage(l);return}e.openConfirm({kind:"delete_pinned_page",title:e.t("confirm.delete_pinned_page.title",{page:M}),consequence:a===1?e.t("confirm.delete_pinned_page.body_one"):e.t("confirm.delete_pinned_page.body_many",{count:R(a,e.hass,0)}),confirmLabel:e.t("confirm.delete_pinned_page.confirm"),danger:!0,onConfirm:()=>e.entity.deletePinnedPage(l)})},le=(a,g)=>{o&&(ne(e),e.pinnedSelectedIndex===a?e.pinnedSelectedIndex=null:e.pinnedSelectedIndex!==null&&e.pinnedSelectedIndex>a&&(e.pinnedSelectedIndex-=1),e.entity.savePinnedGridState(Mt(c,i,d).filter(($,T)=>T!==a)),e.announcePolite(e.t("dialogs.pinned_removed_status",{item:g})))},We=(a,g)=>{if(!o||a.button!==0||a.target?.closest("button, .pinned-tile-resize-handle"))return;let $=a.currentTarget,T=$.closest(".pinned-grid-canvas");if(!T)return;Wo.set(e,a.pointerType||"mouse");let x=At(a.clientX,a.clientY,T.getBoundingClientRect(),lt(T),i,d);Fo(e,"move",a,g,l,$,T,X(x.col-g.col,0,g.colSpan-1),X(x.row-g.row,0,g.rowSpan-1),Sa($.closest(".pinned-grid-editor")))},Fe=(a,g)=>{if(!a.active)return;a.dragEl?.style&&(a.dragEl.style.setProperty("--drag-x",`${a.pendingDx}px`),a.dragEl.style.setProperty("--drag-y",`${a.pendingDy}px`));let $=null;for(let O of a.pageTabRects){let E=O.rect;if(a.pendingClientX>=E.left&&a.pendingClientX<=E.right&&a.pendingClientY>=E.top&&a.pendingClientY<=E.bottom){O.page!==a.page&&($=O.page);break}}if($!==a.dropTargetPage&&(a.dropTargetPage=$,e.host.requestUpdate()),$!==null)return;let T=At(a.pendingClientX,a.pendingClientY,a.canvasRect,a.isRtl,i,d),x=X(T.col-a.grabOffsetCols,0,i-a.colSpan),A=X(T.row-a.grabOffsetRows,0,d-a.rowSpan);if(!g&&x===a.targetCol&&A===a.targetRow)return;let N=x===a.originCol&&A===a.originRow||et(c,v,a.itemIndex,a.page,x,A,i,d)!==null;$a(a,{targetCol:x,targetRow:A,valid:N},g)&&(a.targetCol=x,a.targetRow=A,a.valid=N,e.host.requestUpdate())},ht=a=>{let g=ie.get(e);if(!g||g.mode!=="move"||g.pointerId!==a.pointerId)return;let $=!1;if(!g.active){if(Math.hypot(a.clientX-g.startX,a.clientY-g.startY)<_a)return;g.active=!0,$=!0}if(g.dragEl=a.currentTarget,g.pendingDx=a.clientX-g.startX,g.pendingDy=a.clientY-g.startY,g.pendingClientX=a.clientX,g.pendingClientY=a.clientY,$){g.rafId!==null&&typeof cancelAnimationFrame=="function"&&(cancelAnimationFrame(g.rafId),g.rafId=null),Fe(g,!0);return}if(g.rafId===null){let T=()=>{g.rafId=null,Fe(g,!1)};typeof requestAnimationFrame=="function"?g.rafId=requestAnimationFrame(T):T()}},pe=(a,g,$)=>{let T=ie.get(e);if(!T||T.mode!=="move"||T.pointerId!==a.pointerId)return;let x=ne(e);if(!(!x||!x.active)){if(Lt.set(e,Date.now()+250),!g&&x.dropTargetPage!==null&&x.dropTargetPage!==x.page){let A=e.entity.movePinnedTileToPage(x.itemIndex,x.dropTargetPage);A!==null&&e.announcePolite(e.t("dialogs.pinned_moved_page_status",{item:$,page:b(A)}));return}if(!g&&x.valid&&(x.targetCol!==x.originCol||x.targetRow!==x.originRow)){let A=et(c,v,x.itemIndex,x.page,x.targetCol,x.targetRow,i,d);if(A){e.entity.savePinnedGridState(A),e.announcePolite(e.t("dialogs.pinned_moved_status",{item:$,row:x.targetRow+1,col:x.targetCol+1}));return}}e.host.requestUpdate()}},re=(a,g)=>{if(!o||a.button!==0)return;a.stopPropagation(),a.preventDefault();let $=a.currentTarget;Fo(e,"resize",a,g,l,$,$.closest(".pinned-grid-canvas")),e.host.requestUpdate()},Ne=a=>{if(!a.active)return;let g=At(a.pendingClientX,a.pendingClientY,a.canvasRect,a.isRtl,i,d),$=X(g.col-a.originCol+1,1,i-a.originCol),T=X(g.row-a.originRow+1,1,d-a.originRow);if($===a.targetColSpan&&T===a.targetRowSpan)return;let x=$===a.colSpan&&T===a.rowSpan||Le(v,a.itemIndex,a.page,a.originCol,a.originRow,$,T,i,d);($!==a.targetColSpan||T!==a.targetRowSpan||x!==a.valid)&&(a.targetColSpan=$,a.targetRowSpan=T,a.valid=x,e.host.requestUpdate())},vt=a=>{let g=ie.get(e);if(!(!g||g.mode!=="resize"||g.pointerId!==a.pointerId)&&(g.pendingClientX=a.clientX,g.pendingClientY=a.clientY,g.rafId===null)){let $=()=>{g.rafId=null,Ne(g)};typeof requestAnimationFrame=="function"?g.rafId=requestAnimationFrame($):$()}},Ce=(a,g,$)=>{let T=ie.get(e);if(!T||T.mode!=="resize"||T.pointerId!==a.pointerId)return;let x=ne(e);if(x){if(Lt.set(e,Date.now()+250),!g&&x.valid&&(x.targetColSpan!==x.colSpan||x.targetRowSpan!==x.rowSpan)){let A=xt(c,v,x.itemIndex,x.targetColSpan,x.targetRowSpan,i,d);if(A){e.entity.savePinnedGridState(A),e.announcePolite(e.t("dialogs.pinned_resized_status",{item:$,colSpan:x.targetColSpan,rowSpan:x.targetRowSpan}));return}}e.host.requestUpdate()}},Ke=(a,g,$,T,x,A)=>{if(!o)return;let N=X(g.colSpan+x,1,i),O=X(g.rowSpan+A,1,d);if(N===g.colSpan&&O===g.rowSpan)return;let E=xt(c,v,g.index,N,O,i,d);E&&(e.entity.savePinnedGridState(E),e.announcePolite(e.t("dialogs.pinned_resized_status",{item:T,colSpan:N,rowSpan:O})),Ko(a,$))},Ee=(a,g)=>{if(a.key!=="ArrowUp"&&a.key!=="ArrowDown"&&a.key!=="ArrowLeft"&&a.key!=="ArrowRight")return null;let $=lt(g)?-1:1;return{dCol:a.key==="ArrowRight"?$:a.key==="ArrowLeft"?-$:0,dRow:a.key==="ArrowDown"?1:a.key==="ArrowUp"?-1:0}},Pe=(a,g,$,T)=>{let x=a.currentTarget;if(a.target!==x)return;if(a.key==="Enter"||a.key===" "){a.preventDefault(),e.entity.openShortcutModal("pinned_items",g.index);return}if(a.key==="Delete"||a.key==="Backspace"){if(!o)return;a.preventDefault(),le(g.index,T);return}let A=Ee(a,x);if(!A||!o)return;if(a.preventDefault(),a.shiftKey){Ke(x,g,$,T,A.dCol,A.dRow);return}let N=X(g.col+A.dCol,0,i-g.colSpan),O=X(g.row+A.dRow,0,d-g.rowSpan);if(N===g.col&&O===g.row)return;let E=et(c,v,g.index,g.page,N,O,i,d);E&&(e.entity.savePinnedGridState(E),e.announcePolite(e.t("dialogs.pinned_moved_status",{item:T,row:O+1,col:N+1})),Ko(x,$))},ue=Array.from({length:p},(a,g)=>g),oe=[];for(let a=0;a<d;a+=1)for(let g=0;g<i;g+=1)oe.push({col:g,row:a});return r`<div class="pinned-grid-editor">
    <p class="row-description">${e.t("dialogs.pinned_desc")}</p>
    <div class="pinned-page-bar">
      <div role="tablist" aria-label=${e.t("dialogs.pinned_pages_aria")} class="pinned-page-tabs">
        ${ue.map(a=>{let g=a===l,$=!!(L&&L.active&&L.mode==="move"&&L.dropTargetPage===a);return r`<button
            type="button"
            id=${`pinned-page-tab-${a}`}
            data-pinned-page-index=${String(a)}
            role="tab"
            aria-selected=${g?"true":"false"}
            aria-controls="pinned-grid-tabpanel"
            tabindex=${g?"0":"-1"}
            @click=${()=>Me(a)}
            @keydown=${T=>{if(T.key!=="ArrowLeft"&&T.key!=="ArrowRight"&&T.key!=="Home"&&T.key!=="End")return;T.preventDefault();let x=T.currentTarget.parentElement,A=lt(x),N=!A&&T.key==="ArrowLeft"||A&&T.key==="ArrowRight",O=T.key==="Home"?0:T.key==="End"?p-1:N?(a-1+p)%p:(a+1)%p;Me(O,x?.querySelector(`#pinned-page-tab-${O}`))}}
            class="pinned-page-tab ${g?"active":""}${$?" drop-target":""}"
          >${b(a)}</button>`})}
      </div>
      <div class="pinned-page-bar-end">
        <button type="button" id="btn-pinned-add-page" ?disabled=${!o||p>=ke} @click=${()=>{!o||p>=ke||(ne(e),e.pinnedSelectedIndex=null,e.pinnedExtraPages=Math.max(0,e.pinnedExtraPages)+1,e.pinnedActivePage=p,e.host.requestUpdate())}} class="btn btn-secondary btn-compact">${e.t("dialogs.pinned_add_page")}</button>
        <span class="chip pinned-grid-dims-chip">${e.t("dialogs.pinned_grid_dims",{cols:i,rows:d})}</span>
      </div>
    </div>

    <div id="pinned-grid-tabpanel" role="tabpanel" aria-labelledby=${`pinned-page-tab-${l}`}>
      <div class="pinned-page-controls">
        <div class="stacked-field pinned-page-title-field">
          <label for="pinned-page-title-input">${e.t("dialogs.pinned_page_title_label")}</label>
          <input type="text" id="pinned-page-title-input" maxlength=${String(Zt)} placeholder=${e.t("dialogs.pinned_page_title_placeholder")} ?disabled=${!o} .value=${H(y)} @change=${a=>te(a.currentTarget)} @keydown=${a=>{se(a)&&(a.preventDefault(),te(a.currentTarget))}} />
        </div>
        ${p>1?r`<div class="pinned-page-order-btns" role="group" aria-label=${e.t("dialogs.pinned_reorder_page_aria")}>
                <button type="button" id="btn-pinned-move-page-prev" ?disabled=${!o||l<=0} aria-label=${e.t("dialogs.pinned_move_page_prev")} title=${e.t("dialogs.pinned_move_page_prev")} @click=${()=>{!o||l<=0||(e.entity.reorderPinnedPage(l,l-1),e.announcePolite(e.t("dialogs.pinned_page_moved_status",{page:M,position:l})))}} class="btn btn-secondary btn-compact"><ha-icon .icon=${"mdi:chevron-left"} aria-hidden="true"></ha-icon></button>
                <button type="button" id="btn-pinned-move-page-next" ?disabled=${!o||l>=p-1} aria-label=${e.t("dialogs.pinned_move_page_next")} title=${e.t("dialogs.pinned_move_page_next")} @click=${()=>{!o||l>=p-1||(e.entity.reorderPinnedPage(l,l+1),e.announcePolite(e.t("dialogs.pinned_page_moved_status",{page:M,position:l+2})))}} class="btn btn-secondary btn-compact"><ha-icon .icon=${"mdi:chevron-right"} aria-hidden="true"></ha-icon></button>
              </div>
              <button type="button" id="btn-pinned-delete-page" ?disabled=${!o} @click=${Te} class="btn btn-danger btn-compact">${e.t("dialogs.pinned_delete_page")}</button>`:_}
      </div>

      ${v.hasReflow?r`<div id="pinned-reflow-banner" role="status" class="alert alert-info pinned-reflow-banner">
            <div class="alert-body"><span>${e.t("dialogs.pinned_reflow_notice",{cols:i,rows:d})}</span></div>
            <button type="button" id="btn-pinned-pack-grid" ?disabled=${!o} @click=${()=>{e.entity.savePinnedGridState(Mt(c,i,d)),e.announcePolite(e.t("dialogs.pinned_packed_status"))}} class="btn btn-secondary btn-compact">${e.t("dialogs.pinned_pack_to_grid")}</button>
          </div>`:_}

      <div class="pinned-device-stage">
        <div
          id="pinned-device-screen"
          style="--screen-w: ${n.screenW}; --screen-h: ${n.screenH}; --screen-frame-w: ${n.frameMaxWidthPx}px; --screen-radius: ${n.borderRadiusCss}; --screen-hdr-top: ${n.headerTopPercent}%; --screen-home-bot: ${n.homeBarBottomPercent}%; --grid-inset-x: ${n.insetXPercent}%; --grid-inset-top: ${n.insetTopPercent}%; --grid-inset-bot: ${n.insetBottomPercent}%;"
          class="pinned-device-screen ${f?"is-round":""}"
        >
          <div class="pinned-screen-chrome-header" aria-hidden="true">
            <span class="pinned-screen-title">${y||e.t("dialogs.pinned_page_title_placeholder")}</span>
            ${p>1?r`<div class="pinned-screen-pips">${ue.map(a=>r`<span class="pinned-screen-pip ${a===l?"active":""}"></span>`)}</div>`:_}
          </div>

          <div id="pinned-grid-canvas" role="region" aria-label=${e.t("dialogs.pinned_grid_aria",{page:M})} style="--grid-cols: ${i}; --grid-rows: ${d};" class="pinned-grid-canvas ${f?"is-round":""}">
            ${oe.map(a=>r`<div aria-hidden="true" style="--grid-col: ${a.col+1}; --grid-row: ${a.row+1};" class="pinned-grid-slot-guide"></div>`)}
            ${oe.map(a=>S.has(a.row*i+a.col)?_:r`<button type="button" ?disabled=${!o||c.length>=ce} data-grid-cell="${a.col},${a.row}" aria-label=${e.t("dialogs.pinned_add_cell_aria",{row:a.row+1,col:a.col+1})} style="--grid-col: ${a.col+1}; --grid-row: ${a.row+1};" @click=${()=>e.entity.openShortcutModal("pinned_items",null,{page:l,col:a.col,row:a.row})} class="pinned-grid-empty-cell"><ha-icon .icon=${"mdi:plus"} aria-hidden="true"></ha-icon></button>`)}

            ${je(m,a=>D[a.index]??`${a.item.kind}|${a.item.target}|${a.item.action}#${a.index}`,a=>{let g=D[a.index]??`${a.item.kind}|${a.item.target}|${a.item.action}#${a.index}`,$=No(e,a.item,q,u),T=!!(L&&L.active&&L.page===l&&L.itemIndex===a.index),x=e.pinnedSelectedIndex===a.index,A=a.colSpan>1||a.rowSpan>1,N=a.colSpan>=2&&a.rowSpan===1,O=Qe(a.item.accent);return r`<div
                  role="group"
                  aria-roledescription="pinned tile"
                  tabindex="0"
                  aria-label=${e.t("dialogs.pinned_tile_aria",{title:$.displayTitle,row:a.row+1,col:a.col+1,colSpan:a.colSpan,rowSpan:a.rowSpan})}
                  data-pinned-tile-key=${g}
                  data-pinned-tile-index=${String(a.index)}
                  style="--grid-col: ${a.col+1}; --grid-row: ${a.row+1}; --grid-w: ${a.colSpan}; --grid-h: ${a.rowSpan}; ${O}"
                  @pointerdown=${E=>We(E,a)}
                  @pointermove=${ht}
                  @pointerup=${E=>pe(E,!1,$.displayTitle)}
                  @pointercancel=${E=>pe(E,!0,$.displayTitle)}
                  @lostpointercapture=${E=>pe(E,!0,$.displayTitle)}
                  @click=${E=>{if(!E.target?.closest("button, .pinned-tile-resize-handle")&&!(Date.now()<(Lt.get(e)??0))){if(ya()||Wo.get(e)==="touch"){e.pinnedSelectedIndex=a.index,e.host.requestUpdate();return}e.entity.openShortcutModal("pinned_items",a.index)}}}
                  @keydown=${E=>Pe(E,a,g,$.displayTitle)}
                  class="${ka(a)}${T?" is-dragging":""}${x?" is-selected":""}"
                >
                  <div class="pinned-tile-top-bar">
                    <div class="pinned-tile-meta-badges">
                      ${A?r`<span class="pinned-tile-span-badge">${a.colSpan}×${a.rowSpan}</span>`:_}
                      ${a.item.confirm?r`<span title=${e.t("dialogs.pinned_confirm_badge_title")} class="pinned-tile-confirm-badge"><ha-icon .icon=${"mdi:shield-check"} aria-hidden="true"></ha-icon><span class="sr-only">${e.t("dialogs.pinned_confirm_required")}</span></span>`:_}
                    </div>
                    <div class="pinned-tile-actions">
                      <button type="button" aria-label=${e.t("action.edit_item",{item:$.displayTitle})} @click=${E=>{E.stopPropagation(),e.entity.openShortcutModal("pinned_items",a.index)}} class="pinned-tile-action-btn"><ha-icon .icon=${"mdi:pencil"} aria-hidden="true"></ha-icon></button>
                      <button type="button" ?disabled=${!o||c.length>=ce} aria-label=${e.t("action.duplicate_item",{item:$.displayTitle})} title=${e.t("action.duplicate_item",{item:$.displayTitle})} @click=${E=>{E.stopPropagation(),e.entity.duplicatePinnedTile(a.index),e.announcePolite(e.t("dialogs.pinned_duplicated_status",{item:$.displayTitle}))}} class="pinned-tile-action-btn"><ha-icon .icon=${"mdi:content-copy"} aria-hidden="true"></ha-icon></button>
                      <button type="button" ?disabled=${!o} aria-label=${e.t("action.remove_item",{item:$.displayTitle})} @click=${E=>{E.stopPropagation(),le(a.index,$.displayTitle)}} class="pinned-tile-action-btn danger"><ha-icon .icon=${"mdi:delete-outline"} aria-hidden="true"></ha-icon></button>
                    </div>
                  </div>

                  <div class="pinned-tile-content">
                    <span class=${Ze(a.item.badge_style,a.item.accent)} style=${O||_} aria-hidden="true">
                      <ha-icon .icon=${$.iconSlug} aria-hidden="true"></ha-icon>
                    </span>
                    ${N?r`<span class="pinned-tile-text-stack"><span class="pinned-tile-label">${$.displayTitle}</span><span class="pinned-tile-sub">${$.shortMeta}</span></span>`:r`<span class="pinned-tile-label">${$.displayTitle}</span>${A||$.liveValue||a.item.kind==="page"?r`<span class="pinned-tile-sub">${$.shortMeta}</span>`:_}`}
                  </div>

                  <button
                    type="button"
                    ?disabled=${!o}
                    aria-label=${e.t("dialogs.pinned_resize_tile")}
                    title=${e.t("dialogs.pinned_resize_tile")}
                    @pointerdown=${E=>re(E,a)}
                    @pointermove=${vt}
                    @pointerup=${E=>Ce(E,!1,$.displayTitle)}
                    @pointercancel=${E=>Ce(E,!0,$.displayTitle)}
                    @lostpointercapture=${E=>Ce(E,!0,$.displayTitle)}
                    @click=${E=>E.stopPropagation()}
                    @keydown=${E=>{let we=E.currentTarget,s=Ee(E,we);s&&(E.preventDefault(),E.stopPropagation(),Ke(we,a,g,$.displayTitle,s.dCol,s.dRow))}}
                    class="pinned-tile-resize-handle"
                  ></button>
                </div>`})}

            ${j?r`<div aria-hidden="true" style="--grid-col: ${j.targetCol+1}; --grid-row: ${j.targetRow+1}; --grid-w: ${j.targetColSpan}; --grid-h: ${j.targetRowSpan};" class="pinned-grid-ghost ${j.valid?"valid":"invalid"}"></div>`:_}
          </div>

          ${h?r`<div class="pinned-screen-home-bar" aria-hidden="true"></div>`:_}
        </div>

        ${n.hasKnownDimensions?r`<span class="pinned-screen-caption">${e.t(f?"dialogs.pinned_screen_dims_round":"dialogs.pinned_screen_dims",{width:R(n.screenW,e.hass,0),height:R(n.screenH,e.hass,0)})}</span>`:_}

        ${k!==null?(()=>{let a=No(e,k.item,q,u);return r`<div id="pinned-selection-toolbar" role="toolbar" aria-label=${e.t("dialogs.pinned_toolbar_aria")} class="pinned-selection-toolbar">
                <span class="pinned-selection-summary">${e.t("dialogs.pinned_toolbar_selected",{item:a.displayTitle})}</span>
                <div class="pinned-selection-actions">
                  <button type="button" id="btn-pinned-toolbar-edit" @click=${()=>e.entity.openShortcutModal("pinned_items",k.index)} class="btn btn-secondary btn-compact">${e.t("action.edit")}</button>
                  <button type="button" id="btn-pinned-toolbar-duplicate" ?disabled=${!o||c.length>=ce} @click=${()=>{e.entity.duplicatePinnedTile(k.index),e.announcePolite(e.t("dialogs.pinned_duplicated_status",{item:a.displayTitle}))}} class="btn btn-secondary btn-compact">${e.t("action.duplicate")}</button>
                  ${p>1?r`<select id="select-pinned-toolbar-move-page" aria-label=${e.t("dialogs.pinned_toolbar_move_page")} ?disabled=${!o} .value=${C(String(l))} @change=${g=>{let $=Number(g.currentTarget.value);if(!Number.isInteger($)||$===l)return;let T=e.entity.movePinnedTileToPage(k.index,$);T!==null&&(e.pinnedSelectedIndex=k.index,e.announcePolite(e.t("dialogs.pinned_moved_page_status",{item:a.displayTitle,page:b(T)})))}}>
                        ${ue.map(g=>r`<option value=${String(g)} .selected=${C(g===l)}>${b(g)}</option>`)}
                      </select>`:_}
                  <button type="button" id="btn-pinned-toolbar-remove" ?disabled=${!o} aria-label=${e.t("action.remove_item",{item:a.displayTitle})} @click=${()=>le(k.index,a.displayTitle)} class="btn btn-danger btn-compact">${e.t("action.delete")}</button>
                </div>
              </div>`})():_}
      </div>
    </div>

    ${c.length===0?r`<p class="empty-state">${e.t("dialogs.pinned_empty")}</p>`:_}

    ${P.length>0?r`<div class="pinned-copy-bar">
          <label for="pinned-copy-source-select" class="pinned-copy-label">${e.t("dialogs.pinned_copy_from_label")}</label>
          <select id="pinned-copy-source-select" aria-label=${e.t("dialogs.pinned_copy_from_aria")} ?disabled=${!o} .value=${C(Q)} @change=${a=>{e.pinnedCopySourceSubentryId=a.currentTarget.value,e.host.requestUpdate()}}>
            ${P.map(a=>{let g=typeof a.pinned_count=="number"?a.pinned_count===1?e.t("dialogs.pinned_copy_device_option_one",{name:a.title}):e.t("dialogs.pinned_copy_device_option_many",{name:a.title,count:R(a.pinned_count,e.hass,0)}):a.title;return r`<option value=${a.subentry_id} .selected=${C(a.subentry_id===Q)}>${g}</option>`})}
          </select>
          <button type="button" id="btn-pinned-copy-from" ?disabled=${!o||ye} @click=${()=>$e(Q)} class="btn btn-secondary btn-compact">${e.t("dialogs.pinned_copy_layout_btn")}</button>
        </div>`:_}

    <div class="pinned-grid-footer">
      <button type="button" id="btn-add-pinned-item" ?disabled=${!o||c.length>=ce} @click=${()=>e.entity.openShortcutModal("pinned_items",null)} class="btn btn-primary">${e.t("dialogs.pinned_add_tile")}</button>
      <span class="row-description pinned-grid-count">${e.t("dialogs.pinned_tile_count",{count:R(c.length,e.hass,0),max:R(ce,e.hass,0)})}</span>
    </div>
  </div>`}var zt=class extends qo{static styles=[zo,Uo,Ao,Io,nt,Lo];disconnectedCallback(){this.store&&ne(this.store),super.disconnectedCallback()}render(){return this.store?xa(this.store):_}};typeof customElements<"u"&&!customElements.get("latter-pinned-grid-editor")&&customElements.define("latter-pinned-grid-editor",zt);var Go=600,Ma=new Set($t.map(e=>e.iana));function jo(e){return e.host?.renderRoot??null}function Yo(e){if(!e.can("devices.write"))return!1;let t=e.state?.config||{},o=It(e.entity.getPref("world_clocks")?.value??t.world_clocks??"");if(o.length>=wt)return!1;let n=jo(e),i=n?.getElementById("cfg-world_clock_new_label"),d=n?.getElementById("cfg-world_clocks_add"),f=ee(i?.value??e.worldClockNewLabel),h=(d?.value??e.worldClockNewZone).trim();return!f||!it(h)||o.some(c=>c.iana===h&&c.label.toLowerCase()===f.toLowerCase())?!1:(e.worldClockNewLabel="",e.worldClockNewZone="",i&&(i.value=""),d&&(d.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),e.entity.stageDeviceSetting("world_clocks",Rt([...o,{label:f,iana:h}])),!0)}function Xo(e){let t=e.can("devices.write"),o=e.state?.config||{},n=ee(e.entity.getPref("local_clock_label")?.value??o.local_clock_label??""),i=It(e.entity.getPref("world_clocks")?.value??o.world_clocks??""),d=i.length>=wt;for(;e.worldClockRowKeys.length<i.length;)e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`);e.worldClockRowKeys.length>i.length&&(e.worldClockRowKeys.length=i.length);let f=l=>r`
    ${l&&!Ma.has(l)?r`<option value=${l} .selected=${C(!0)}>${l}</option>`:_}
    ${$t.map(m=>r`<option value=${m.iana} .selected=${C(m.iana===l)}>${m.label}</option>`)}
  `,h=(l,m,S)=>{e.entity.stageDeviceSetting("world_clocks",Rt(l),m,S)},c=(l,m,S,y,b=!0)=>{let M=i[l];if(!M)return;let q=(m.iana??M.iana).trim();if(!it(q))return;let L=m.label!==void 0?ee(m.label,ge.clock_label_max_bytes,b):M.label;!L.trim()||i.some((P,F)=>F!==l&&P.iana===q&&P.label.toLowerCase()===L.trim().toLowerCase())||h(i.map((P,F)=>F===l?{label:L.trim(),iana:q}:{...P}),S,y)},u=(l,m)=>{if(!t||l<0||m<0||l>=i.length||m>=i.length||l===m)return;let S=[...i],[y]=S.splice(l,1);if(y){if(S.splice(m,0,y),e.worldClockRowKeys.length===i.length){let[b]=e.worldClockRowKeys.splice(l,1);b!==void 0&&e.worldClockRowKeys.splice(m,0,b)}h(S)}},v=()=>{if(!t||d)return;let l=jo(e),m=l?.getElementById("cfg-world_clock_new_label"),S=l?.getElementById("cfg-world_clocks_add"),y=ee(m?.value??e.worldClockNewLabel),b=(S?.value??e.worldClockNewZone).trim();if(!y){e.showToast(e.t("dialogs.toast_enter_city"),!0),m?.focus();return}if(!it(b)){e.showToast(e.t("dialogs.toast_select_tz"),!0),S?.focus();return}if(i.some(M=>M.iana===b&&M.label.toLowerCase()===y.toLowerCase())){e.showToast(e.t("dialogs.toast_dup_world_clock"),!0);return}e.worldClockNewLabel="",e.worldClockNewZone="",m&&(m.value=""),S&&(S.value=""),e.worldClockRowSeq+=1,e.worldClockRowKeys.push(`wc-${e.worldClockRowSeq}`),h([...i,{label:y,iana:b}],"btn-world_clock_add")},p=(l,m,S,y,b)=>{let M=ee(l.value);if(!M){l.value=S,e.showToast(e.t("dialogs.toast_city_empty"),!0);return}l.value=M,c(m,{label:M},y),b&&e.entity.flushAllPendingSettings()};return r`<div class="settings-list">
    ${Se(e,"time_format",{description:e.t("dev_interface.time_format_desc"),binding:{kind:"device",domId:"cfg-modal-time_format"}})}
    ${De({id:"time-local-clock-label",label:e.t("dialogs.local_clock_label"),forId:"cfg-modal-local_clock_label",description:e.t("dialogs.local_clock_desc"),control:r`<input
        type="text"
        id="cfg-modal-local_clock_label"
        maxlength=${String(ge.clock_label_max_bytes)}
        enterkeyhint="done"
        placeholder=${e.t("dialogs.optional_label_placeholder")}
        ?disabled=${!t}
        .value=${H(n)}
        @input=${l=>e.entity.stageDeviceSetting("local_clock_label",ee(l.currentTarget.value,ge.clock_label_max_bytes,!1),"cfg-modal-local_clock_label",Go)}
        @change=${l=>{let m=l.currentTarget;m.value=ee(m.value),e.entity.stageDeviceSetting("local_clock_label",m.value,"cfg-modal-local_clock_label")}}
        @keydown=${l=>{if(!se(l))return;l.preventDefault();let m=l.currentTarget;m.value=ee(m.value),e.entity.stageDeviceSetting("local_clock_label",m.value,"cfg-modal-local_clock_label"),e.entity.flushAllPendingSettings()}}
      />`})}
    ${Se(e,"show_utc_clock",{label:e.t("dialogs.show_utc_label"),description:e.t("dialogs.show_utc_desc"),binding:{kind:"device",domId:"cfg-modal-show_utc_clock"}})}
    ${De({id:"time-world-clocks",label:e.t("dialogs.world_clocks_label"),description:e.t("dialogs.world_clocks_desc"),stacked:!0,control:r`<div class="stack">
        ${i.length>0?Ho({id:"world-clocks-list",ariaLabel:e.t("dialogs.world_clocks_aria"),items:i,getKey:(l,m)=>e.worldClockRowKeys[m]||`wc-row-${m}`,getLabel:l=>l.label,canMoveItem:()=>t,onReorder:u,overlay:e.localeOverlay,renderContent:(l,m)=>{let S=`cfg-world_clock_${m+1}_label`,y=`cfg-world_clock_${m+1}_zone`;return r`<div class="list-row-main">
                  <div class="stacked-field">
                    <label for=${S}>${e.t("dialogs.world_clock_city_label",{index:m+1})}</label>
                    <input
                      type="text"
                      id=${S}
                      maxlength=${String(ge.clock_label_max_bytes)}
                      enterkeyhint="done"
                      placeholder=${e.t("dialogs.city_label_placeholder")}
                      ?disabled=${!t}
                      .value=${H(l.label)}
                      @input=${b=>{let M=ee(b.currentTarget.value,ge.clock_label_max_bytes,!1);M.trim()&&c(m,{label:M},S,Go,!1)}}
                      @change=${b=>p(b.currentTarget,m,l.label,S,!1)}
                      @keydown=${b=>{se(b)&&(b.preventDefault(),p(b.currentTarget,m,l.label,S,!0))}}
                    />
                  </div>
                  <div class="stacked-field">
                    <label for=${y}>${e.t("dialogs.world_clock_zone_label",{index:m+1})}</label>
                    <select
                      id=${y}
                      ?disabled=${!t}
                      .value=${C(l.iana)}
                      @change=${b=>c(m,{iana:b.currentTarget.value},y)}
                    >
                      ${f(l.iana)}
                    </select>
                  </div>
                </div>`},renderActions:(l,m)=>po(e.t("action.remove_item",{item:`${l.label} (${l.iana})`}),()=>{t&&(m>=0&&m<e.worldClockRowKeys.length&&e.worldClockRowKeys.splice(m,1),h(i.filter((S,y)=>y!==m)))},!t)}):_}
        <div class="list-row">
          <div class="list-row-main">
            <div class="stacked-field">
              <label for="cfg-world_clock_new_label">${e.t("dialogs.new_city_label")}</label>
              <input
                type="text"
                id="cfg-world_clock_new_label"
                maxlength=${String(ge.clock_label_max_bytes)}
                enterkeyhint="done"
                placeholder=${e.t("dialogs.city_label_placeholder")}
                ?disabled=${!t||d}
                .value=${H(e.worldClockNewLabel)}
                @input=${l=>{e.worldClockNewLabel=l.currentTarget.value,e.host.requestUpdate()}}
                @keydown=${l=>{se(l)&&(l.preventDefault(),v())}}
              />
            </div>
            <div class="stacked-field">
              <label for="cfg-world_clocks_add">${e.t("dialogs.add_time_zone")}</label>
              <select
                id="cfg-world_clocks_add"
                ?disabled=${!t||d}
                .value=${C(e.worldClockNewZone)}
                @change=${l=>{e.worldClockNewZone=l.currentTarget.value,e.host.requestUpdate()}}
              >
                <option value="" .selected=${C(!e.worldClockNewZone)}>
                  ${d?e.t("dialogs.max_world_clocks"):e.t("dialogs.select_tz_placeholder")}
                </option>
                ${d?_:f(e.worldClockNewZone)}
              </select>
            </div>
          </div>
          <button
            type="button"
            id="btn-world_clock_add"
            ?disabled=${!t||d}
            @click=${()=>v()}
            class="btn btn-primary"
          >
            ${e.t("action.add")}
          </button>
        </div>
      </div>`})}
  </div>`}function rt(e,t,o){let n=e.filter(h=>Ve(h,o)),i=new Map(n.map(h=>[h.token,h])),d=new Set,f=[];for(let h of t){let c=i.get(h);!c||d.has(h)||(d.add(h),f.push({token:h,label:c.label,enabled:!0}))}for(let h of n)d.has(h.token)||f.push({token:h.token,label:h.label,enabled:!1});return f}var dt=(e,t)=>t?e:e.map(o=>({...o,disabled:!0}));function Dt(e,t,o,n){let i=new Set(e);return[...e.map(d=>({token:d,label:o(d),enabled:!0,disabled:!n})),...t.filter(d=>!i.has(d)).map(d=>({token:d,label:o(d),enabled:!1,disabled:!n}))]}function Z(e,t,o,n,i){return Se(e,t,{label:i?.label,description:i?.description,binding:{kind:"device",domId:o,caps:n}})}function he(e,t){return De({id:t.rowId,label:t.label,description:t.description,stacked:!0,control:t.emptyText!==void 0?r`<p class="empty-state">${t.emptyText}</p>`:Oo({id:t.pillId,ariaLabel:t.label,items:t.items,onToggle:(o,n)=>t.canWrite&&t.onToggle(o,n),onReorder:t.canWrite?t.onReorder:void 0,overlay:e.localeOverlay})})}var Ta={music_default_tab:"dialogs.music_default_tab_desc",album_art_style:"dialogs.music_album_art_style_desc",music_overlay_style:"dialogs.music_overlay_style_desc",music_auto_open:"dialogs.music_auto_open_desc"},Ca=["music_default_tab","album_art_style","music_overlay_style","music_auto_open","album_sort_order","artist_album_sort_order","podcast_sort_order"],Ea=[{key:"camera_framing",descKey:"dialogs.camera_framing_desc"},{key:"camera_carousel_interval",descKey:"dialogs.camera_carousel_interval_desc"},{key:"camera_stream_mode",descKey:"dialogs.camera_stream_mode_desc"},{key:"camera_hud_timeout",descKey:"dialogs.camera_hud_timeout_desc"},{key:"camera_doorbell_popup",descKey:"dialogs.camera_doorbell_popup_desc"}];function Pa(e){let t=e.appConfigModal.app;if(!t)return _;let o=e.state,n=o?.config||{},i=o?.capabilities,d=e.can("devices.write"),f=e.t(Jt[t]),h,c=_,u=!0,v=p=>()=>{e.entity.closeAppConfigModal(),p()};if(t==="pinned")u=!1,h=r`<latter-pinned-grid-editor .store=${e}></latter-pinned-grid-editor>`;else if(t==="home_hub"){let p=e.entity.getSystemBroadcastSpeakers(),l=new Map((o?.catalog?.ma_speakers||[]).map(m=>[m.id,m]));h=r`<div class="settings-list">
      ${he(e,{pillId:"home-categories-pills",label:e.t("dialogs.home_cats_label"),description:e.t("dialogs.home_cats_desc"),items:dt(rt(Gt,e.entity.getEnabledHomeCategories(),i),d),canWrite:d,onToggle:(m,S)=>e.entity.toggleHomeCategoryToken(m,S),onReorder:(m,S)=>e.entity.reorderHomeCategories(m,S)})}
      ${he(e,{rowId:"home-broadcast-speakers-row",pillId:"broadcast-speakers-pills",label:e.t("dialogs.broadcast_speakers_label"),description:e.t("dialogs.broadcast_speakers_desc"),items:Dt(e.entity.getBroadcastSpeakers(),p,m=>kt(l.get(m)?.name,m),d),canWrite:d,emptyText:p.length===0?e.t("dialogs.broadcast_speakers_empty_system"):void 0,onToggle:(m,S)=>e.entity.toggleBroadcastSpeaker(m,S),onReorder:(m,S)=>e.entity.reorderBroadcastSpeakers(m,S)})}
      ${Z(e,"nav_bar_overflow","cfg-modal-hh-nav_bar_overflow",i,{description:e.t("dialogs.nav_bar_overflow_desc")})}
    </div>`,c=r`<button type="button" @click=${v(()=>e.openSystemSection("shared_entities","card-whole-home"))} class="btn btn-text">${e.t("action.open_shared_entities")}</button>`}else if(t==="cameras"){let p=e.entity.getSystemCameraEntities(),l=e.entity.getVisibleCameras(),m=e.entity.getCarouselCameras(),S=new Map((o?.catalog?.cameras||[]).map(P=>[P.id,P])),y=o?.system_config?.camera_configs||{},b=P=>String(y[P]?.label||"").trim()||kt(S.get(P)?.name,P),M=e.entity.getPinnedCamera(),q=M?b(M):"",L=e.entity.getPref("camera_default_view"),j=L&&!M&&String(L.value)==="pinned"?{...L,value:"grid"}:L;h=r`<div class="settings-list">
      ${p.length>0?Pt({id:"cfg-modal-camera_pinned_entity",label:e.t("dialogs.camera_pinned_label"),description:e.t("dialogs.camera_pinned_desc"),disabled:!d,value:M,rawOptions:[{value:"",label:e.t("dialogs.camera_pinned_none")},...l.map(P=>({value:P,label:b(P)}))],onChange:P=>e.entity.setPinnedCamera(P)}):_}
      ${Se(e,"camera_default_view",{description:e.t("dialogs.camera_default_view_desc"),binding:{kind:"device",pref:j,domId:"cfg-modal-camera_default_view",caps:i,fallbackValue:!M&&n.camera_default_view==="pinned"?"grid":void 0,optionDisabled:P=>P==="pinned"&&!M,optionLabel:P=>P==="pinned"&&M?e.t("dialogs.camera_default_pinned_option",{camera:q}):e.tPrefOption("camera_default_view",P)}})}
      ${Ea.map(({key:P,descKey:F})=>Z(e,P,`cfg-modal-${P}`,i,{description:e.t(F)}))}
      ${he(e,{rowId:"camera-visible-row",pillId:"camera-visible-pills",label:e.t("dialogs.camera_visible_label"),description:e.t("dialogs.camera_visible_desc"),items:Dt(l,p,b,d),canWrite:d,emptyText:p.length===0?e.t("dialogs.cameras_empty_system"):void 0,onToggle:(P,F)=>e.entity.toggleVisibleCamera(P,F),onReorder:(P,F)=>e.entity.reorderVisibleCameras(P,F)})}
      ${p.length>0?he(e,{rowId:"camera-carousel-row",pillId:"camera-carousel-pills",label:e.t("dialogs.camera_carousel_label"),description:e.t("dialogs.camera_carousel_desc"),items:Dt(m,l,b,d),canWrite:d,onToggle:(P,F)=>e.entity.toggleCarouselCamera(P,F),onReorder:(P,F)=>e.entity.reorderCarouselCameras(P,F)}):_}
    </div>`,c=r`<button type="button" id="btn-cameras-open-shared" @click=${v(()=>e.openSystemSection("shared_entities","card-cameras-doorbell"))} class="btn btn-text">${e.t("action.open_shared_entities")}</button>`}else if(t==="area")h=r`<div class="settings-list">
      ${he(e,{pillId:"area-categories-pills",label:e.t("dialogs.area_cats_label"),description:e.t("dialogs.area_cats_desc"),items:dt(rt(Kt,e.entity.getEnabledAreaCategories(),i),d),canWrite:d,onToggle:(p,l)=>e.entity.toggleAreaCategoryToken(p,l),onReorder:(p,l)=>e.entity.reorderAreaCategories(p,l)})}
      ${Z(e,"nav_bar_overflow","cfg-modal-nav_bar_overflow",i,{description:e.t("dialogs.nav_bar_overflow_desc")})}
    </div>`,c=r`<button type="button" id="btn-area-open-pinned" @click=${v(()=>e.openSystemSection("shared_entities","card-area-pinned"))} class="btn btn-text">${e.t("dialogs.manage_area_pinned")}</button>`;else if(t==="music")h=r`<div class="settings-list">
      ${Ca.map(p=>{let l=Ta[p];return Z(e,p,`cfg-modal-${p}`,i,{description:l?e.t(l):void 0})})}
    </div>`,c=r`<button type="button" id="btn-music-open-audio" @click=${v(()=>e.openDeviceSection("audio_voice","card-music-playback"))} class="btn btn-text">${e.t("dialogs.configure_music_speaker")}</button>`;else if(t==="remote"){let p=o?.system_config?.remote_groups||[],l=(o?.system_devices||[]).find(y=>y.subentry_id===e.activeSubentryId),m=String(n.device_remote_group||l?.device_remote_group||"area_auto").trim()||"area_auto",S=[{value:"area_auto",label:e.t("dialogs.remote_follow_area")},...p.map(y=>({value:`group:${y.id}`,label:e.t("dialogs.remote_group_option",{name:y.name})})),{value:"all",label:e.t("dialogs.remote_all_system")}];if(!S.some(y=>y.value===m)){let y=m.startsWith("group:")?m.slice(6):m;S.push({value:m,label:e.t("dialogs.remote_missing_group",{id:y})})}h=r`<div class="settings-list">
      ${Pt({id:"cfg-modal-device_remote_group",label:e.t("dialogs.remote_group_label"),description:e.t("dialogs.remote_group_desc"),disabled:!d,value:m,rawOptions:S,onChange:y=>e.entity.stageDeviceSetting("device_remote_group",y,"cfg-modal-device_remote_group")})}
    </div>`,c=r`<button type="button" @click=${v(()=>e.openSystemSection("remotes","card-remote-groups"))} class="btn btn-text">${e.t("dialogs.manage_remote_groups")}</button>`}else if(t==="weather")h=r`<div class="settings-list">
      ${Z(e,"weather_app_background","cfg-modal-weather_app_background",i,{label:e.t("dialogs.weather_bg_label"),description:e.t("dialogs.weather_bg_desc")})}
    </div>`,c=r`<button type="button" id="btn-weather-open-shared" @click=${v(()=>e.openSystemSection("shared_entities","card-whole-home"))} class="btn btn-text">${e.t("action.open_shared_entities")}</button>`;else if(t==="time")u=!1,h=Xo(e);else if(t==="clock")h=r`<div class="settings-list">
      ${Z(e,"clock_face","cfg-modal-clock_face",i)}
      ${Z(e,"time_format","cfg-modal-time_format",i)}
      ${Z(e,"show_clock_seconds","cfg-modal-show_clock_seconds",i,{description:e.t("dialogs.show_clock_seconds_desc")})}
      ${Z(e,"clock_show_weather","cfg-modal-clock_show_weather",i,{description:e.t("dialogs.clock_show_weather_desc")})}
      ${Z(e,"clock_show_alarm","cfg-modal-clock_show_alarm",i,{description:e.t("dialogs.clock_show_alarm_desc")})}
    </div>`;else if(t==="calendar")h=r`<div class="settings-list">
      ${Z(e,"calendar_default_tab","cfg-modal-calendar_default_tab",i,{description:e.t("dialogs.calendar_default_tab_desc")})}
      ${Z(e,"calendar_lookahead_days","cfg-modal-calendar_lookahead_days",i,{label:e.t("dialogs.calendar_lookahead_label"),description:e.t("dialogs.calendar_lookahead_desc")})}
      ${Z(e,"calendar_week_start","cfg-modal-calendar_week_start",i,{label:e.t("dialogs.calendar_week_start_label"),description:e.t("dialogs.calendar_week_start_desc")})}
    </div>`,c=r`<button type="button" @click=${v(()=>e.openSystemSection("shared_entities","card-calendars"))} class="btn btn-text">${e.t("action.open_shared_entities")}</button>`;else if(t==="tools")h=r`<div class="settings-list">
      ${he(e,{pillId:"tools-items-pills",label:e.t("dialogs.tools_label"),description:e.t("dialogs.tools_desc"),items:dt(rt(jt,e.entity.getEnabledToolsItems(),i),d),canWrite:d,onToggle:(p,l)=>e.entity.toggleToolItemToken(p,l),onReorder:(p,l)=>e.entity.reorderToolsItems(p,l)})}
    </div>`;else{let p=uo({required_cap:"games"},o?.live,e.localeOverlay),l=d&&p.supported,m=e.t("dialogs.games_desc");h=r`<div class="settings-list">
      ${he(e,{pillId:"games-items-pills",label:e.t("dialogs.games_label"),description:p.hint?`${m} (${p.hint})`:m,items:dt(rt(Yt,e.entity.getEnabledGamesItems(),i),l),canWrite:l,onToggle:(S,y)=>e.entity.toggleGameItemToken(S,y),onReorder:(S,y)=>e.entity.reorderGamesItems(S,y)})}
    </div>`}return r`<div class="dialog-body">
    <h1 id="latter-app-config-title" class="dialog-title">${f}</h1>
    ${h}
    <div class="dialog-actions">
      ${c}
      <button
        type="button"
        id="app-config-done-btn"
        @click=${()=>{t==="time"&&Yo(e),e.entity.closeAppConfigModal()}}
        class="btn ${u?"btn-primary":"btn-secondary"}"
      >
        ${e.t("action.done")}
      </button>
    </div>
  </div>`}function Vo(e){let t=e.appConfigModal.open,o=t&&e.appConfigModal.app==="pinned";return W({id:"latter-app-config-modal",dialogClass:o?"grid-editor-dialog":"shortcut-dialog",open:t,suspended:e.confirmModal.open,labelledBy:"latter-app-config-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:()=>e.appConfigModal.open&&e.entity.closeAppConfigModal(),body:t?Pa(e):_})}function Ia(e){let t=e.getContext("2d");if(!t)return;let o=e.width,n=o/2,i=t.createImageData(o,o),d=i.data;for(let f=0;f<o;f+=1)for(let h=0;h<o;h+=1){let c=h-n,u=f-n,v=Math.hypot(c,u),p=(f*o+h)*4;if(v>n){d[p+3]=0;continue}let[l,m,S]=io((Math.atan2(u,c)*180/Math.PI+360)%360,Math.min(1,v/n),1);d[p]=l,d[p+1]=m,d[p+2]=S,d[p+3]=255}t.putImageData(i,0,0)}function Zo(e,t){let o=e.getBoundingClientRect();if(!o.width||!o.height)return null;let n=o.width/2,i=o.height/2,d=t.clientX-o.left-n,f=t.clientY-o.top-i,h=Math.min(1,Math.hypot(d,f)/Math.min(n,i));return no((Math.atan2(f,d)*180/Math.PI+360)%360,h,1)}var ct=new WeakMap;function xe(e){let t=ct.get(e);t&&(t.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId),t.rafId=null,t.pendingHex=null),e.cancelTransientTimer("color_wheel_raf")}function Ut(e,t){let o=t.pendingHex;t.pendingHex=null,o&&e.colorWheelModal.open&&e.host.isConnected!==!1&&o!==e.colorWheelModal.hex&&(e.colorWheelModal={...e.colorWheelModal,hex:o},e.host.requestUpdate())}function Qo(e,t){let o=ct.get(e);o||(o={rafId:null,pendingHex:null},ct.set(e,o)),t!==(o.pendingHex??e.colorWheelModal.hex)&&(o.pendingHex=t,o.rafId===null&&(typeof requestAnimationFrame=="function"?(e.registerTransientTimer("color_wheel_raf",()=>xe(e)),o.rafId=requestAnimationFrame(()=>{o.rafId=null,Ut(e,o),e.cancelTransientTimer("color_wheel_raf")})):Ut(e,o)))}function Ra(e,t){if(t.colorWheelModal.open&&!t.colorWheelModal.painted){let o=e.getElementById("latter-cw-canvas");o&&(Ia(o),t.colorWheelModal.painted=!0)}else t.colorWheelModal.open||(xe(t),t.colorWheelModal.painted&&(t.colorWheelModal.painted=!1))}function Jo(e){let t=e.colorWheelModal,o=()=>{e.colorWheelModal.open&&!e.colorWheelModal.busy&&(xe(e),e.colorWheelModal.painted=!1,e.clearFieldError("latter-cw-hex"),e.tools.closeColorWheelModal())};if(!t.open)return xe(e),t.painted&&(t.painted=!1),W({id:"latter-cw-modal",open:!1,suspended:e.confirmModal.open,busy:t.busy,labelledBy:"latter-cw-title",errorMessage:e.modalError,onRequestClose:o,body:_});let n=u=>{let v=u,p=v.currentTarget;p.hasPointerCapture?.(v.pointerId)&&p.releasePointerCapture(v.pointerId);let l=ct.get(e);l&&(l.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(l.rafId),l.rafId=null,Ut(e,l),e.cancelTransientTimer("color_wheel_raf"))},i=St(t.hex),d=i?t.hex:lo(e.host),f=e.fieldErrors["latter-cw-hex"]||"",h=!!f||t.hex.trim()!==""&&!i,c=t.targetScope==="device"?e.can("devices.write"):e.can("system.write");return W({id:"latter-cw-modal",open:!0,suspended:e.confirmModal.open,busy:t.busy,labelledBy:"latter-cw-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:o,onAfterOpenSync:()=>{e.host.shadowRoot&&Ra(e.host.shadowRoot,e)},body:r`<div class="dialog-body">
      <h1 id="latter-cw-title" class="dialog-title">${e.t("dialogs.cw_title")}</h1>
      <div class="color-wheel" aria-hidden="true">
        <canvas
          id="latter-cw-canvas"
          width="220"
          height="220"
          @pointerdown=${u=>{let v=u.currentTarget;v.setPointerCapture?.(u.pointerId);let p=Zo(v,u);p&&p!==e.colorWheelModal.hex&&(xe(e),e.colorWheelModal={...e.colorWheelModal,hex:p},e.host.requestUpdate())}}
          @pointermove=${u=>{if(u.buttons===0)return;let v=Zo(u.currentTarget,u);v&&Qo(e,v)}}
          @pointerup=${n}
          @pointercancel=${n}
          @lostpointercapture=${n}
        ></canvas>
      </div>
      <div class="color-hex-row">
        <input
          type="color"
          id="latter-cw-native"
          aria-label=${e.t("dialogs.cw_color_aria")}
          .value=${C(d)}
          @input=${u=>{e.clearFieldError("latter-cw-hex"),Qo(e,u.currentTarget.value.toUpperCase())}}
          @change=${u=>{let v=u.currentTarget.value.toUpperCase();xe(e),e.clearFieldError("latter-cw-hex"),v!==e.colorWheelModal.hex&&(e.colorWheelModal={...e.colorWheelModal,hex:v},e.host.requestUpdate())}}
        />
        <input
          type="text"
          id="latter-cw-hex"
          aria-label=${e.t("dialogs.cw_hex_aria")}
          aria-invalid=${h?"true":_}
          aria-describedby=${f?"latter-cw-hex-error":_}
          placeholder="#RRGGBB"
          maxlength="7"
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${H(t.hex)}
          @input=${u=>{let v=u.currentTarget.value.toUpperCase();St(v)&&e.clearFieldError("latter-cw-hex"),e.colorWheelModal={...e.colorWheelModal,hex:v},e.host.requestUpdate()}}
        />
      </div>
      ${f?r`<span id="latter-cw-hex-error" class="field-error-text">${f}</span>`:_}
      <div class="stacked-field">
        <label for="latter-cw-name">${e.t("dialogs.cw_name_label")}</label>
        <input
          type="text"
          id="latter-cw-name"
          maxlength=${String(K.custom_color_name_max_len)}
          placeholder=${e.t("dialogs.cw_name_placeholder")}
          .value=${H(t.name)}
          @input=${u=>{e.colorWheelModal={...e.colorWheelModal,name:u.currentTarget.value}}}
        />
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${t.busy} @click=${o} class="btn btn-secondary">${e.t("action.cancel")}</button>
        <button type="button" ?disabled=${t.busy||!c} @click=${()=>{e.tools.saveColorWheelSelection()}} class="btn btn-primary">
          ${e.t("action.save_color")}
        </button>
      </div>
    </div>`})}function ea(e){let t=e.resetModal,o=()=>{e.resetModal.open&&!e.resetModal.busy&&e.tools.closeResetDeviceModal()},n=e.state?.config?.kind==="ble_tag";return W({id:"latter-reset-modal",dialogClass:"confirm-dialog",open:t.open,suspended:e.confirmModal.open,busy:t.busy,labelledBy:"latter-reset-title",describedBy:t.open?"latter-reset-desc":"",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:o,body:t.open?r`<div class="dialog-body">
          <div class="dialog-header-row">
            <h1 id="latter-reset-title" class="dialog-title">${e.t("confirm.reset_device.title")}</h1>
            <span class="chip chip-warning confirm-blast-badge">${e.t("confirm.blast_radius_one")}</span>
          </div>
          <div class="settings-list">
            ${n?_:be({id:"latter-reset-device-settings",label:e.t("confirm.reset_device.device_settings"),description:e.t("confirm.reset_device.device_settings_desc"),disabled:t.busy,checked:t.deviceSettings,onChange:i=>{e.resetModal={...e.resetModal,deviceSettings:i},e.host.requestUpdate()}})}
            ${be({id:"latter-reset-latter-options",label:e.t("confirm.reset_device.latter_options"),description:n?e.t("confirm.reset_ble_tag.latter_desc"):e.t("confirm.reset_device.latter_options_desc"),disabled:t.busy,checked:t.latterOptions,onChange:i=>{e.resetModal={...e.resetModal,latterOptions:i},e.host.requestUpdate()}})}
          </div>
          <p id="latter-reset-desc" class="dialog-text">
            ${n?e.t("confirm.reset_ble_tag.body"):e.t("confirm.reset_device.body")}
          </p>
          <div class="dialog-actions with-secondary">
            <button
              type="button"
              ?disabled=${t.busy||!e.activeSubentryId}
              @click=${()=>{e.tools.exportBackup(e.activeSubentryId)}}
              class="btn btn-text btn-compact"
            >
              ${e.t("action.download_backup_first")}
            </button>
            <div class="dialog-actions-end">
              <button type="button" autofocus ?disabled=${t.busy} @click=${o} class="btn btn-secondary">
                ${e.t("action.cancel")}
              </button>
              <button
                type="button"
                id="latter-reset-confirm-btn"
                ?disabled=${t.busy||!e.can("devices.write")||(n||!t.deviceSettings)&&!t.latterOptions}
                @click=${()=>{e.tools.confirmResetDevice()}}
                class="btn btn-danger-filled"
              >
                ${e.t("confirm.reset_device.confirm")}
              </button>
            </div>
          </div>
        </div>`:_})}function ta(e){let t=e.addBleModal,o=()=>{e.addBleModal.open&&!e.addBleModal.busy&&(e.clearFieldError("ble-custom-name"),e.clearFieldError("ble-custom-addr"),e.tools.closeAddBleModal())};if(!t.open)return W({id:"latter-add-dev-modal",open:!1,suspended:e.confirmModal.open,busy:t.busy,labelledBy:"latter-add-dev-title",errorMessage:e.modalError,onRequestClose:o,body:_});let n=e.state?.catalog?.persons||[],i=e.state?.discovered_ble_devices||[],d=e.fieldErrors["ble-custom-name"]||"",f=e.fieldErrors["ble-custom-addr"]||"",h=c=>{let u=!e.addBleModal.name.trim(),v=!e.addBleModal.address.trim();u?e.setFieldError("ble-custom-name",e.t("discovered.add_ble_missing_fields")):e.clearFieldError("ble-custom-name"),v?e.setFieldError("ble-custom-addr",e.t("discovered.add_ble_missing_fields")):e.clearFieldError("ble-custom-addr"),(u||v)&&c.currentTarget?.closest(".dialog-body")?.querySelector(u?"#ble-custom-name":"#ble-custom-addr")?.focus(),e.tools.confirmAddBleModal()};return W({id:"latter-add-dev-modal",open:!0,suspended:e.confirmModal.open,busy:t.busy,labelledBy:"latter-add-dev-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:o,body:r`<div class="dialog-body">
      <h1 id="latter-add-dev-title" class="dialog-title">${e.t("dialogs.ble_title")}</h1>
      <p class="dialog-text">${e.t("dialogs.ble_body")}</p>
      <div class="stacked-field">
        <label for="ble-candidate-picker">${e.t("dialogs.ble_discovered_label")}</label>
        <select
          id="ble-candidate-picker"
          .value=${C(t.candidateAddr)}
          @change=${c=>e.tools.selectBleCandidateInModal(c.currentTarget.value)}
        >
          <option value="" .selected=${C(!t.candidateAddr)}>${e.t("dialogs.ble_enter_manually")}</option>
          ${t.candidateAddr&&!i.some(c=>(c.target_address||"")===t.candidateAddr)?r`<option value=${t.candidateAddr} .selected=${C(!0)} disabled>${t.candidateAddr}</option>`:_}
          ${i.map(c=>{let u=c.target_address||"",v=c.label||`${c.title||u}${c.area_name?` (${c.area_name})`:""}`;return r`<option value=${u} .selected=${C(u===t.candidateAddr)}>${v}</option>`})}
        </select>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-name">${e.t("dialogs.ble_name_label")}</label>
        <input
          type="text"
          id="ble-custom-name"
          maxlength=${String(K.device_group_name_max_len)}
          required
          aria-invalid=${d?"true":_}
          aria-describedby=${d?"ble-custom-name-error":_}
          placeholder=${e.t("dialogs.ble_name_placeholder")}
          .value=${H(t.name)}
          @input=${c=>{e.clearFieldError("ble-custom-name"),e.addBleModal={...e.addBleModal,name:c.currentTarget.value}}}
        />
        ${d?r`<span id="ble-custom-name-error" class="field-error-text">${d}</span>`:_}
      </div>
      <div class="stacked-field">
        <label for="ble-custom-addr">${e.t("dialogs.ble_addr_label")}</label>
        <input
          type="text"
          id="ble-custom-addr"
          maxlength=${String(K.entity_id_max_len)}
          required
          aria-invalid=${f?"true":_}
          aria-describedby=${f?"ble-custom-addr-error ble-custom-addr-help":"ble-custom-addr-help"}
          placeholder=${e.t("dialogs.ble_addr_placeholder")}
          spellcheck="false"
          autocorrect="off"
          autocapitalize="none"
          .value=${H(t.address)}
          @input=${c=>{e.clearFieldError("ble-custom-addr"),e.addBleModal={...e.addBleModal,address:c.currentTarget.value}}}
          class="mono"
        />
        ${f?r`<span id="ble-custom-addr-error" class="field-error-text">${f}</span>`:_}
        <span id="ble-custom-addr-help" class="help-text">${e.t("dialogs.ble_addr_help")}</span>
      </div>
      <div class="stacked-field">
        <label for="ble-custom-person">${e.t("dialogs.ble_person_label")}</label>
        <select
          id="ble-custom-person"
          .value=${C(t.assignedPerson)}
          @change=${c=>{e.addBleModal={...e.addBleModal,assignedPerson:c.currentTarget.value}}}
        >
          ${co(n,t.assignedPerson,e.t("common.unassigned"))}
        </select>
      </div>
      <div class="dialog-actions">
        <button type="button" ?disabled=${t.busy} @click=${o} class="btn btn-secondary">${e.t("action.cancel")}</button>
        <button type="button" ?disabled=${t.busy||!e.can("devices.write")} @click=${h} class="btn btn-primary">
          ${e.t("action.add_ble_tag")}
        </button>
      </div>
    </div>`})}function oa(e){let t=e.saveGroupModal,o=!!t.busy,n=()=>{e.saveGroupModal.open&&!e.saveGroupModal.busy&&(e.clearFieldError("save-group-name"),e.groups.closeSaveGroupModal())},i=e.fieldErrors["save-group-name"]||"";return W({id:"latter-save-group-modal",open:t.open,suspended:e.confirmModal.open,busy:o,labelledBy:"latter-save-group-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:n,body:t.open?r`<div class="dialog-body">
          <h1 id="latter-save-group-title" class="dialog-title">${e.t("dialogs.save_group_title")}</h1>
          <p class="dialog-text">${e.t("dialogs.save_group_body")}</p>
          <div class="stacked-field">
            <label for="save-group-name">${e.t("groups.group_name")}</label>
            <input
              type="text"
              id="save-group-name"
              maxlength=${String(K.device_group_name_max_len)}
              required
              aria-invalid=${i?"true":_}
              aria-describedby=${i?"save-group-name-error":_}
              placeholder=${e.t("dialogs.save_group_name_placeholder")}
              .value=${H(t.name)}
              @input=${d=>{e.clearFieldError("save-group-name"),e.saveGroupModal={...e.saveGroupModal,name:d.currentTarget.value}}}
            />
            ${i?r`<span id="save-group-name-error" class="field-error-text">${i}</span>`:_}
          </div>
          <div class="stacked-field">
            <label for="save-group-desc">${e.t("groups.description_optional")}</label>
            <input
              type="text"
              id="save-group-desc"
              maxlength=${String(K.device_group_desc_max_len)}
              placeholder=${e.t("dialogs.save_group_desc_placeholder")}
              .value=${H(t.description)}
              @input=${d=>{e.saveGroupModal={...e.saveGroupModal,description:d.currentTarget.value}}}
            />
          </div>
          <div class="settings-list">
            ${be({id:"save-group-include-display",label:e.t("groups.include_display"),description:e.t("groups.include_display_desc"),checked:!!t.includeDisplay,onChange:d=>{e.saveGroupModal={...e.saveGroupModal,includeDisplay:d},e.host.requestUpdate()}})}
            ${be({id:"save-group-include-interface",label:e.t("groups.include_interface"),description:e.t("groups.include_interface_desc"),checked:!!t.includeInterface,onChange:d=>{e.saveGroupModal={...e.saveGroupModal,includeInterface:d},e.host.requestUpdate()}})}
          </div>
          <div class="dialog-actions">
            <button type="button" ?disabled=${o} @click=${n} class="btn btn-secondary">${e.t("action.cancel")}</button>
            <button
              type="button"
              id="latter-save-group-confirm-btn"
              ?disabled=${o||!e.can("groups.write")}
              @click=${d=>{e.saveGroupModal.name.trim()?e.clearFieldError("save-group-name"):(e.setFieldError("save-group-name",e.t("groups.enter_name_error")),d.currentTarget?.closest(".dialog-body")?.querySelector("#save-group-name")?.focus()),e.groups.confirmSaveGroupModal()}}
              class="btn btn-primary"
            >
              ${e.t("action.save_group")}
            </button>
          </div>
        </div>`:_})}var La="M10,4H4C2.89,4 2,4.89 2,6V18A2,2 0 0,0 4,20H20A2,2 0 0,0 22,18V8C22,6.89 21.1,6 20,6H12L10,4Z",Ue=K.media_import_batch_max,He=Ye;function aa(e){let t=e.mediaImportModal,o=()=>{e.mediaImportModal.open&&!e.mediaImportModal.importing&&e.entity.closeMediaImportModal()};if(!t.open)return W({id:"latter-media-import-modal",dialogClass:"photo-dialog",open:!1,suspended:e.confirmModal.open,busy:t.importing,labelledBy:"latter-media-import-title",errorMessage:e.modalError,onRequestClose:o,body:_});let n=e.state?.photo_collections||[],i=t.images.filter(b=>!b.too_large),d=i.slice(0,Ue),f=new Set(t.selectedPaths),h=d.length>0&&d.every(b=>f.has(b.relpath)),c=Math.max(1,Math.ceil(t.images.length/He)),u=Math.max(1,Math.min(t.page||1,c)),v=t.images.slice((u-1)*He,u*He),p=t.subpath?t.subpath.split("/").filter(Boolean):[],l=(p.length>0?p[p.length-1]:void 0)??(t.root||e.t("media_import.default_root")),m=b=>{if(!f.has(b)&&t.selectedPaths.length>=Ue){e.showToast(e.t("media_import.batch_limit_error",{max:Ue}),!0);return}let M=f.has(b)?t.selectedPaths.filter(q=>q!==b):[...t.selectedPaths,b];e.mediaImportModal={...e.mediaImportModal,selectedPaths:M},e.host.requestUpdate()},S=()=>{if(h){e.mediaImportModal={...e.mediaImportModal,selectedPaths:[]},e.host.requestUpdate();return}e.mediaImportModal={...e.mediaImportModal,selectedPaths:d.map(b=>b.relpath)},i.length>Ue&&e.showToast(e.t("media_import.batch_limit_selected",{max:Ue})),e.host.requestUpdate()},y=t.importing?e.t("media_import.importing_btn"):t.selectedPaths.length===1?e.t("media_import.import_btn_one"):e.t("media_import.import_btn_many",{count:R(t.selectedPaths.length,e.hass,0)});return W({id:"latter-media-import-modal",dialogClass:"photo-dialog",open:!0,suspended:e.confirmModal.open,busy:t.importing,labelledBy:"latter-media-import-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:o,body:r`<div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-media-import-title" class="dialog-title">${e.t("media_import.title")}</h1>
        ${t.roots.length>1?r`<select
              id="media-import-root-select"
              aria-label=${e.t("media_import.root_label")}
              ?disabled=${t.loading||t.importing}
              .value=${C(t.root)}
              @change=${b=>{e.entity.browseMediaFolder(b.currentTarget.value,"")}}
            >
              ${t.roots.map(b=>r`<option value=${b.id} .selected=${C(b.id===t.root)}>${b.name}</option>`)}
            </select>`:_}
      </div>
      <p class="dialog-text">${e.t("media_import.subtitle")}</p>
      ${t.error&&t.error!==e.modalError?r`<div role="alert" class="alert alert-error"><span>${t.error}</span></div>`:_}
      ${t.roots.length>0?r`<nav class="media-breadcrumbs" aria-label=${e.t("media_import.root_label")}>
            ${t.parentSubpath!==null?r`<button
                  type="button"
                  id="btn-media-up"
                  ?disabled=${t.loading||t.importing}
                  @click=${()=>{e.entity.browseMediaFolder(t.root,t.parentSubpath||"")}}
                  class="btn btn-secondary btn-compact"
                >
                  ${e.t("media_import.up_folder")}
                </button>`:_}
            <button
              type="button"
              ?disabled=${t.loading||t.importing||!t.subpath}
              aria-current=${t.subpath?_:"page"}
              @click=${()=>{e.entity.browseMediaFolder(t.root,"")}}
              class="btn btn-text btn-compact"
            >
              ${t.roots.find(b=>b.id===t.root)?.name||t.root}
            </button>
            ${p.map((b,M)=>{let q=p.slice(0,M+1).join("/"),L=M===p.length-1;return r`<span aria-hidden="true">/</span>
                <button
                  type="button"
                  ?disabled=${t.loading||t.importing||L}
                  aria-current=${L?"page":_}
                  @click=${()=>{e.entity.browseMediaFolder(t.root,q)}}
                  class="btn btn-text btn-compact"
                >
                  ${b}
                </button>`})}
            ${i.length>0?r`<button
                  type="button"
                  id="btn-media-select-all"
                  ?disabled=${t.loading||t.importing}
                  @click=${S}
                  class="btn btn-secondary btn-compact"
                >
                  ${h?e.t("media_import.clear_folder_selection"):e.t("media_import.select_all_folder")}
                </button>`:_}
          </nav>`:_}

      <div class="media-scroll-area">
        ${t.loading?r`<div role="status" class="loading-state">${e.t("common.loading")}</div>`:t.roots.length===0&&!t.error?r`<p class="empty-state">${e.t("media_import.empty_roots")}</p>`:t.folders.length===0&&t.images.length===0?r`<p class="empty-state">${e.t("media_import.empty_folder")}</p>`:r`${t.folders.length>0?r`<div class="media-folder-list">
                        ${t.folders.map(b=>r`<button
                            type="button"
                            ?disabled=${t.importing}
                            @click=${()=>{e.entity.browseMediaFolder(t.root,b.subpath)}}
                            class="media-folder-btn"
                          >
                            ${so(La)}
                            <span>${b.name}</span>
                          </button>`)}
                      </div>`:_}
                  ${t.images.length>0?r`<div class="photo-grid">
                        ${v.map(b=>{let M=f.has(b.relpath);return r`<div class="photo-tile ${M?"selected":""}">
                            <button
                              type="button"
                              aria-label=${b.name}
                              aria-pressed=${M?"true":"false"}
                              ?disabled=${b.too_large||t.importing}
                              @click=${()=>m(b.relpath)}
                              class="photo-tile-thumb-btn"
                            >
                              <span class="photo-tile-check-badge" aria-hidden="true">${M?"\u2713":""}</span>
                              ${b.thumb_url?r`<img src=${b.thumb_url} alt="" loading="lazy" decoding="async" width="180" height="180" class="photo-tile-img" />`:_}
                              ${b.too_large?r`<span class="photo-tile-badge">${e.t("media_import.too_large")}</span>`:b.already_imported?r`<span class="photo-tile-badge">${e.t("media_import.already_imported")}</span>`:_}
                            </button>
                            <div class="photo-tile-meta"><span class="photo-tile-name">${b.name}</span></div>
                          </div>`})}
                      </div>
                      ${c>1?r`<nav aria-label=${e.t("common.pagination_nav_aria")} class="photo-pagination">
                            <span class="row-description">
                              ${e.t("photos.page_status",{start:R((u-1)*He+1,e.hass,0),end:R(Math.min(u*He,t.images.length),e.hass,0),total:R(t.images.length,e.hass,0)})}
                            </span>
                            <div class="photo-toolbar-end">
                              <button
                                type="button"
                                id="btn-media-page-prev"
                                ?disabled=${u<=1||t.importing}
                                @click=${()=>{e.mediaImportModal={...e.mediaImportModal,page:Math.max(1,u-1)},e.host.requestUpdate()}}
                                class="btn btn-secondary btn-compact"
                              >
                                ${e.t("photos.prev_page")}
                              </button>
                              <button
                                type="button"
                                id="btn-media-page-next"
                                ?disabled=${u>=c||t.importing}
                                @click=${()=>{e.mediaImportModal={...e.mediaImportModal,page:Math.min(c,u+1)},e.host.requestUpdate()}}
                                class="btn btn-secondary btn-compact"
                              >
                                ${e.t("photos.next_page")}
                              </button>
                            </div>
                          </nav>`:_}`:_}`}
      </div>

      ${t.images.length>0?r`<div class="stack">
            <div class="input-action-row">
              <select
                id="media-import-collection"
                aria-label=${e.t("media_import.collection_label")}
                ?disabled=${t.importing||t.useNewFolderCollection}
                .value=${C(t.collectionId)}
                @change=${b=>{e.mediaImportModal={...e.mediaImportModal,collectionId:b.currentTarget.value},e.host.requestUpdate()}}
              >
                <option value="" .selected=${C(!t.collectionId)}>${e.t("photo_upload.no_collection")}</option>
                ${n.map(b=>r`<option value=${b.id} .selected=${C(t.collectionId===b.id)}>${b.name}</option>`)}
              </select>
              <button
                type="button"
                id="btn-media-new-col-from-folder"
                aria-pressed=${t.useNewFolderCollection?"true":"false"}
                ?disabled=${t.importing}
                @click=${()=>{let b=!t.useNewFolderCollection;e.mediaImportModal={...e.mediaImportModal,useNewFolderCollection:b,newCollectionName:b?l:""},e.host.requestUpdate()}}
                class="btn btn-secondary btn-compact"
              >
                ${e.t("media_import.new_from_folder")}
              </button>
            </div>
            ${t.useNewFolderCollection?r`<div class="stacked-field">
                  <label for="media-import-new-col-name">${e.t("media_import.new_collection_name")}</label>
                  <input
                    type="text"
                    id="media-import-new-col-name"
                    maxlength=${String(K.photo_collection_name_max_len)}
                    ?disabled=${t.importing}
                    .value=${H(t.newCollectionName)}
                    @input=${b=>{e.mediaImportModal={...e.mediaImportModal,newCollectionName:b.currentTarget.value}}}
                  />
                </div>`:_}
          </div>`:_}

      ${t.importing&&e.mediaImportProgress?r`<div class="stack">
            <div role="status" class="photo-upload-status">
              <span>
                ${e.t("media_import.progress_batch",{done:R(e.mediaImportProgress.done,e.hass,0),total:R(e.mediaImportProgress.total,e.hass,0)})}
              </span>
            </div>
            <progress
              aria-label=${e.t("media_import.importing_btn")}
              max=${String(Math.max(1,e.mediaImportProgress.total))}
              value=${String(e.mediaImportProgress.done)}
              class="upload-progress"
            ></progress>
          </div>`:_}

      <div class="dialog-actions">
        <button type="button" ?disabled=${t.importing} @click=${o} class="btn btn-secondary">${e.t("action.cancel")}</button>
        <button
          type="button"
          id="btn-media-import-confirm"
          ?disabled=${t.importing||!e.can("photos.write")||t.selectedPaths.length===0}
          @click=${()=>{e.entity.importSelectedMedia()}}
          class="btn btn-primary"
        >
          ${y}
        </button>
      </div>
    </div>`})}var ia=Ye,Aa=120,st=new WeakMap;function Ht(e){let t=st.get(e);t&&(t.timer!==null&&(clearTimeout(t.timer),t.timer=null),t.committedQuery=e.photoPickerModal.search),e.cancelTransientTimer("photo_picker_search")}function za(e,t){let o=st.get(e);o||(o={timer:null,committedQuery:e.photoPickerModal.search},st.set(e,o)),e.photoPickerModal={...e.photoPickerModal,search:t,page:1},e.cancelTransientTimer("photo_picker_search"),o.timer!==null&&clearTimeout(o.timer),o.timer=setTimeout(()=>{o.timer=null,o.committedQuery=e.photoPickerModal.search,e.cancelTransientTimer("photo_picker_search"),e.photoPickerModal.open&&e.host.isConnected!==!1&&e.entity.loadPhotoPickerPage(!0)},Aa),e.registerTransientTimer("photo_picker_search",()=>Ht(e))}function na(e){let t=e.photoPickerModal,o=!!(e.confirmModal.open||e.photoUploadModal.open),n=()=>{e.photoPickerModal.open&&!e.photoPickerModal.busy&&(Ht(e),e.entity.closePhotoPickerModal())};if(!t.open)return Ht(e),W({id:"latter-photo-picker-modal",dialogClass:"photo-dialog",open:!1,suspended:o,busy:t.busy,labelledBy:"latter-photo-picker-title",errorMessage:e.modalError,onRequestClose:n,body:_});let i=t.target==="screensaver"||t.target==="group_screensaver"||t.target==="batch_screensaver",f=(t.target==="wallpaper"||t.target==="screensaver")&&String(e.state?.config?.display_shape||"square")==="circle"?"circle":"",h=e.state?.photo_collections||[],c=st.get(e),u=c&&c.timer!==null?c.committedQuery:t.search;c&&c.timer===null&&(c.committedQuery=t.search);let v=t.items||[],p=t.total??v.length,l=Math.max(1,t.totalPages||1),m=Math.max(1,Math.min(t.page||1,l)),S=t.collectionPreviewItems||[],y=t.collectionPreviewTotal??S.length,b=t.selectedIds,M=new Set(b),q=k=>{if(t.singleOnly){e.photoPickerModal={...e.photoPickerModal,selectedIds:M.has(k)?[]:[k]},e.host.requestUpdate();return}if(!M.has(k)&&b.length>=K.photo_pool_ids_max){e.showToast(e.t("lists.max_entries_reached",{cap:K.photo_pool_ids_max}),!0);return}let Y=M.has(k)?b.filter(D=>D!==k):[...b,k];e.photoPickerModal={...e.photoPickerModal,selectedIds:Y},e.host.requestUpdate()},L=t.target==="group_wallpaper"||t.target==="group_screensaver"?e.can("groups.write"):e.can("devices.write"),j=!t.busy&&L&&(t.mode==="collection"?!!t.collectionId:b.length>0),P=i?e.t("photo_picker.title_screensaver"):e.t("photo_picker.title_wallpaper"),F=[{id:eo,label:e.t("photos.filter_all")},{id:to,label:e.t("photos.filter_defaults")},{id:oo,label:e.t("photos.filter_my_photos")},{id:ao,label:e.t("photos.filter_uncategorized")}],Q=(k,Y)=>r`
    ${F.map(D=>r`<option value=${D.id} .selected=${C(k===D.id)}>${D.label}</option>`)}
    ${h.map(D=>r`<option value=${D.id} .selected=${C(k===D.id)}>
        ${Y?`${D.name} (${R(D.count,e.hass,0)})`:D.name}
      </option>`)}
  `,_e=()=>{let k={subentryId:e.activeSubentryId,scope:e.currentScope,target:t.target,mode:t.mode,selected:[...b],collection:t.collectionId,search:t.search,filterCollection:t.filterCollection,page:t.page,groupId:t.groupId,singleOnly:t.singleOnly,batchKey:t.batchKey},Y=D=>{if(e.currentScope!==k.scope||k.scope==="device"&&e.activeSubentryId!==k.subentryId)return;let $e=D.length>0&&k.mode==="photos"?k.singleOnly?[D[0]]:Array.from(new Set([...k.selected,...D])).slice(0,K.photo_pool_ids_max):k.selected;e.entity.openPhotoPickerModal(k.target,{groupId:k.groupId,initialMode:k.mode,initialCollectionId:k.collection,initialSelectedIds:$e,singleOnly:k.singleOnly,batchKey:k.batchKey}),e.photoPickerModal={...e.photoPickerModal,search:k.search,filterCollection:k.filterCollection,page:k.page},e.entity.loadPhotoPickerPage(!0)};n(),e.entity.openPhotoUploadModal({defaultCollectionId:k.collection.startsWith("col_")?k.collection:"",onComplete:D=>Y(D)}),e.photoUploadModal={...e.photoUploadModal,onCancel:()=>Y([])}},ye=k=>{e.photoPickerModal={...e.photoPickerModal,mode:k},e.entity.loadPhotoPickerPage(!0)};return W({id:"latter-photo-picker-modal",dialogClass:"photo-dialog",open:!0,suspended:o,busy:t.busy,labelledBy:"latter-photo-picker-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:n,body:r`<div class="dialog-body">
      <div class="dialog-header-row">
        <h1 id="latter-photo-picker-title" class="dialog-title">${P}</h1>
        <button type="button" id="btn-picker-quick-upload" ?disabled=${t.busy} @click=${_e} class="btn btn-secondary btn-compact">
          ${e.t("photos.upload_btn")}
        </button>
      </div>
      ${t.error&&t.error!==e.modalError?r`<div role="alert" class="alert alert-error">${t.error}</div>`:_}
      ${t.singleOnly?_:r`<div
            role="radiogroup"
            aria-label=${e.t("photo_picker.mode_aria")}
            @keydown=${k=>ae(k,["photos","collection"],t.mode,ye,Y=>`#btn-picker-mode-${Y}`)}
            class="segmented"
          >
            ${["photos","collection"].map(k=>r`<button
                type="button"
                id=${`btn-picker-mode-${k}`}
                role="radio"
                aria-checked=${t.mode===k?"true":"false"}
                tabindex=${t.mode===k?"0":"-1"}
                @click=${()=>ye(k)}
                class=${t.mode===k?"active":""}
              >
                ${e.t(k==="photos"?"photo_picker.mode_photos":"photo_picker.mode_collection")}
              </button>`)}
          </div>`}

      ${t.mode==="collection"?r`<div class="stack">
            <div class="stacked-field">
              <label for="photo-picker-collection-select">${e.t("photo_picker.collection_label")}</label>
              <select
                id="photo-picker-collection-select"
                .value=${C(t.collectionId)}
                @change=${k=>{e.photoPickerModal={...e.photoPickerModal,collectionId:k.currentTarget.value},e.entity.loadPhotoPickerPage(!0)}}
              >
                ${Q(t.collectionId,!0)}
              </select>
            </div>
            <div class="photo-pool-preview">
              ${S.length>0?r`<div class="photo-pool-thumbs">
                    ${S.slice(0,5).map(k=>r`<img src=${k.thumb_url||""} alt=${k.name||k.id} loading="lazy" decoding="async" width="48" height="48" class="photo-pool-thumb ${f}" />`)}
                  </div>`:_}
              <div class="photo-pool-info">
                <span class="photo-pool-title">${xo(e,t.collectionId)}</span>
                <span class="photo-pool-meta">
                  ${y===1?e.t("sys_overview.photos_count_one"):e.t("sys_overview.photos_count_many",{count:R(y,e.hass,0)})}
                </span>
              </div>
            </div>
          </div>`:r`<div class="stack">
            <search class="photo-toolbar">
              <input
                type="search"
                id="photo-picker-search"
                aria-label=${e.t("photos.search_aria")}
                placeholder=${e.t("photos.search_placeholder")}
                .value=${H(t.search)}
                @input=${k=>za(e,k.currentTarget.value)}
                class="photo-search-input"
              />
              <select
                id="photo-picker-filter-col"
                aria-label=${e.t("photo_picker.collection_label")}
                .value=${C(t.filterCollection)}
                @change=${k=>{e.photoPickerModal={...e.photoPickerModal,filterCollection:k.currentTarget.value,page:1},e.entity.loadPhotoPickerPage(!0)}}
              >
                ${Q(t.filterCollection,!1)}
              </select>
            </search>
            <div class="photo-toolbar">
              <span class="row-description">
                ${t.singleOnly?e.t("photo_picker.single_hint"):e.t("photo_picker.custom_hint")}
              </span>
              <span class="chip chip-primary">
                ${b.length===1?e.t("photo_picker.custom_selected_one"):e.t("photo_picker.custom_selected_many",{count:R(b.length,e.hass,0)})}
              </span>
              ${b.length>0?r`<button
                    type="button"
                    id="btn-picker-clear-custom"
                    ?disabled=${t.busy}
                    @click=${()=>{e.photoPickerModal={...e.photoPickerModal,selectedIds:[]},e.host.requestUpdate()}}
                    class="btn btn-text btn-compact"
                  >
                    ${e.t("photos.clear_selection")}
                  </button>`:_}
            </div>
            ${t.loading&&v.length===0?r`<p class="loading-state">${e.t("shell.loading")}</p>`:p===0?r`<p class="empty-state">
                    ${u.trim()?e.t("photo_picker.no_search_matches"):e.t("photo_picker.empty")}
                  </p>`:r`<div class="photo-picker-grid">
                    ${v.map(k=>{let Y=M.has(k.id),D=k.thumb_url||"";return r`<button
                        type="button"
                        data-photo-id=${k.id}
                        aria-pressed=${Y?"true":"false"}
                        @click=${()=>q(k.id)}
                        class="photo-picker-item ${Y?"selected":""}"
                      >
                        ${D?r`<img src=${D} alt="" loading="lazy" decoding="async" width="56" height="56" class="photo-picker-thumb ${f}" />`:r`<span class="photo-picker-thumb ${f}" aria-hidden="true"></span>`}
                        <span class="photo-picker-name">${k.name||k.id}</span>
                        ${So(k)?r`<span class="chip chip-primary">${e.t("photos.badge_dynamic")}</span>`:_}
                      </button>`})}
                  </div>
                  ${l>1?r`<nav aria-label=${e.t("common.pagination_nav_aria")} class="photo-pagination">
                        <span class="row-description">
                          ${e.t("photos.page_status",{start:R((m-1)*ia+1,e.hass,0),end:R(Math.min(m*ia,p),e.hass,0),total:R(p,e.hass,0)})}
                        </span>
                        <div class="photo-toolbar-end">
                          <button
                            type="button"
                            id="btn-picker-page-prev"
                            ?disabled=${m<=1||t.busy||t.loading}
                            @click=${()=>{e.photoPickerModal={...e.photoPickerModal,page:Math.max(1,m-1)},e.entity.loadPhotoPickerPage(!0)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("photos.prev_page")}
                          </button>
                          <button
                            type="button"
                            id="btn-picker-page-next"
                            ?disabled=${m>=l||t.busy||t.loading}
                            @click=${()=>{e.photoPickerModal={...e.photoPickerModal,page:Math.min(l,m+1)},e.entity.loadPhotoPickerPage(!0)}}
                            class="btn btn-secondary btn-compact"
                          >
                            ${e.t("photos.next_page")}
                          </button>
                        </div>
                      </nav>`:_}`}
          </div>`}

      <div class="dialog-actions">
        <button type="button" ?disabled=${t.busy} @click=${n} class="btn btn-secondary">${e.t("action.cancel")}</button>
        <button
          type="button"
          id="btn-picker-apply"
          ?disabled=${!j}
          @click=${()=>{e.entity.applyPhotoPickerModal()}}
          class="btn btn-primary"
        >
          ${e.t("photo_picker.apply_btn")}
        </button>
      </div>
    </div>`})}var sa=1024,Da=16,V=new Map,la=new WeakMap,Oe=new Map,Ua=new WeakMap,Ha=new WeakMap,Ot=new WeakMap;function Oa(e,t,o=sa){if(e<=0||t<=0)return{width:0,height:0,downscaled:!1};let n=Math.max(e,t);if(n<=o)return{width:e,height:t,downscaled:!1};let i=o/n;return{width:Math.max(1,Math.round(e*i)),height:Math.max(1,Math.round(t*i)),downscaled:!0}}function ve(e){e.onload=null,e.onerror=null,e.src=""}function qa(e){e.disposed=!0,e.listeners.clear(),e.loadingImg&&(ve(e.loadingImg),e.loadingImg=null);let t=e.source;if(e.source=null,!!t)if(typeof t.close=="function")try{t.close()}catch{}else typeof HTMLCanvasElement<"u"&&t instanceof HTMLCanvasElement?(t.width=0,t.height=0):"src"in t&&ve(t)}function pt(e){if(!e)return;let t=V.get(e);t&&(V.delete(e),qa(t))}function Ba(e){let t=Array.from(e.listeners);e.listeners.clear();for(let o of t)o()}function ut(e,t,o,n,i,d){e.loadingImg=null,e.source=t,e.naturalWidth=o,e.naturalHeight=n,e.previewWidth=i,e.previewHeight=d,Ba(e)}function ra(e,t,o,n,i,d,f){if(t.disposed||V.get(e)!==t){ve(o),t.loadingImg=null;return}if(typeof document<"u"){let h=document.createElement("canvas");h.width=d,h.height=f;let c=h.getContext("2d");if(c){c.drawImage(o,0,0,d,f),ve(o),ut(t,h,n,i,d,f);return}}ut(t,o,n,i,n,i)}function da(e,t){if(!e||typeof Image>"u")return null;let o=V.get(e);if(o)return V.delete(e),V.set(e,o),o.source&&o.previewWidth>0&&o.previewHeight>0?o:(o.disposed||o.listeners.add(t),null);if(V.size>=Da){let h=V.keys().next().value;h&&pt(h)}let n={source:null,naturalWidth:0,naturalHeight:0,previewWidth:0,previewHeight:0,loadingImg:null,listeners:new Set([t]),disposed:!1};V.set(e,n);let i=new Image;i.crossOrigin="anonymous",i.decoding="async",n.loadingImg=i;let d=!1,f=()=>{if(d)return;if(d=!0,i.onload=null,n.disposed||V.get(e)!==n){ve(i),n.loadingImg=null;return}let h=i.naturalWidth,c=i.naturalHeight;if(h<=0||c<=0){pt(e);return}let u=Oa(h,c,sa);if(!u.downscaled){ut(n,i,h,c,h,c);return}if(typeof createImageBitmap=="function"){createImageBitmap(i,{resizeWidth:u.width,resizeHeight:u.height,resizeQuality:"medium"}).then(v=>{if(ve(i),n.loadingImg=null,n.disposed||V.get(e)!==n){try{v.close?.()}catch{}return}ut(n,v,h,c,v.width||u.width,v.height||u.height)}).catch(()=>ra(e,n,i,h,c,u.width,u.height));return}ra(e,n,i,h,c,u.width,u.height)};return i.onload=f,i.onerror=()=>V.get(e)===n?pt(e):ve(i),i.src=e,i.complete&&i.naturalWidth>0&&f(),n.source&&n.previewWidth>0?n:null}function ca(e,t,o,n,i){let d=e.width,f=e.height,h=`${t}|${o?.previewWidth??0}x${o?.previewHeight??0}|${n.x},${n.y},${n.zoom}|${i}|${d}x${f}`;if(la.get(e)===h)return!1;let c=e.getContext("2d");if(!c)return!1;if(la.set(e,h),c.clearRect(0,0,d,f),c.fillStyle="#111111",c.fillRect(0,0,d,f),o?.source&&o.previewWidth>0&&o.previewHeight>0){let u=wo(o.previewWidth,o.previewHeight,d,f,n);c.save(),i==="round"&&(c.beginPath(),c.arc(d/2,f/2,Math.min(d,f)/2,0,Math.PI*2),c.clip()),c.drawImage(o.source,u.sx,u.sy,u.sw,u.sh,0,0,d,f),c.restore()}return c.save(),i!=="round"&&(c.strokeStyle="rgba(255, 255, 255, 0.28)",c.lineWidth=1,c.beginPath(),c.moveTo(d/3,0),c.lineTo(d/3,f),c.moveTo(2*d/3,0),c.lineTo(2*d/3,f),c.moveTo(0,f/3),c.lineTo(d,f/3),c.moveTo(0,2*f/3),c.lineTo(d,2*f/3),c.stroke()),(i==="square"||i==="round")&&(c.strokeStyle=i==="round"?"rgba(255, 255, 255, 0.72)":"rgba(255, 255, 255, 0.65)",c.lineWidth=i==="round"?2:1.5,i==="square"&&c.setLineDash([6,4]),c.beginPath(),c.arc(d/2,f/2,Math.min(d,f)/2-(i==="round"?1:2),0,Math.PI*2),c.stroke()),c.restore(),!0}function qt(e){let t=Oe.get(e);t&&(Oe.delete(e),typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId))}function gt(e,t){if(t.photoUploadModal.open&&!t.photoUploadModal.uploading&&t.photoUploadModal.files.length>0){let o=t.photoUploadModal,n=o.files[o.activeIndex]||o.files[0],i=e.getElementById("latter-upload-crop-canvas");if(i&&n){let d=n.objectUrl,f=da(d,()=>{if(!t.photoUploadModal.open||t.photoUploadModal.uploading||!t.host.isConnected)return;(t.photoUploadModal.files[t.photoUploadModal.activeIndex]||t.photoUploadModal.files[0])?.objectUrl===d&&qe(e,t,!0)});f&&(n.width!==f.naturalWidth||n.height!==f.naturalHeight)&&(n.width=f.naturalWidth,n.height=f.naturalHeight),ca(i,d,f,n.crop,o.previewAspect)}}if(t.photoEditModal.open&&t.photoEditModal.photoId){let o=t.photoEditModal,n=o.photo??t.photoKnownMetaCache.get(o.photoId)??null,i=e.getElementById("latter-edit-crop-canvas");if(i&&n){let d=n.orig_url||n.thumb_url||"",f=da(d,()=>{if(!t.photoEditModal.open||!t.host.isConnected)return;let h=t.photoEditModal.photo??t.photoKnownMetaCache.get(t.photoEditModal.photoId)??null;(h?.orig_url||h?.thumb_url||"")===d&&qe(e,t,!0)});ca(i,d,f,o.crop,o.previewAspect)}}}function qe(e,t,o){let n=Oe.get(t);if(n){n.root=e,o||(n.activeOnly=!1);return}if(typeof requestAnimationFrame!="function"){gt(e,t);return}let i={rafId:0,activeOnly:o,root:e};i.rafId=requestAnimationFrame(()=>{Oe.delete(t),gt(i.root,t)}),Oe.set(t,i)}function pa(e,t){let o=t.photoUploadModal.open&&!t.photoUploadModal.uploading&&t.photoUploadModal.files.length>0,n=t.photoEditModal.open&&!!t.photoEditModal.photoId;!o&&!n?qt(t):qe(e,t,!0)}function ua(e,t,o){let n=e.get(t);if(n)for(let i of n)o.has(i)||pt(i);e.set(t,o)}function mt(e){let t=e?.getRootNode?.();return t&&typeof t.getElementById=="function"?t:null}function ga(e){let{store:t,aspect:o,disabled:n}=e,i=tt(o),d=e.getCrop(),f=[{id:"square",label:t.t("photo_edit.aspect_square")},{id:"round",label:t.t("photo_edit.aspect_round")},{id:"widescreen",label:t.t("photo_edit.aspect_widescreen")}],h=u=>{let v=u,p=v.currentTarget,l=Ot.delete(p);p.classList.remove("dragging"),p.hasPointerCapture?.(v.pointerId)&&p.releasePointerCapture(v.pointerId),l&&e.onCommit(p)},c=`${R(d.zoom,t.hass,2,2)}\xD7`;return r`<div
      role="radiogroup"
      aria-label=${t.t("photo_edit.aspect_aria")}
      @keydown=${u=>ae(u,f.map(v=>v.id),o,e.onSelectAspect)}
      class="segmented"
    >
      ${f.map(u=>r`<button type="button" role="radio" aria-checked=${o===u.id?"true":"false"} tabindex=${o===u.id?"0":"-1"} @click=${()=>e.onSelectAspect(u.id)} class=${o===u.id?"active":""}>${u.label}</button>`)}
    </div>
    <canvas
      id=${e.canvasId}
      role="application"
      tabindex="0"
      aria-label=${t.t("photo_edit.crop_canvas_aria")}
      aria-describedby=${e.hintId}
      width=${String(i.width)}
      height=${String(i.height)}
      @pointerdown=${u=>{if(n)return;let v=u.currentTarget;v.setPointerCapture?.(u.pointerId),v.classList.add("dragging"),Ot.set(v,{pointerId:u.pointerId,lastX:u.clientX,lastY:u.clientY})}}
      @pointermove=${u=>{if(n)return;let v=u.currentTarget,p=Ot.get(v);if(!p||p.pointerId!==u.pointerId)return;let l=u.clientX-p.lastX,m=u.clientY-p.lastY;if(l===0&&m===0)return;p.lastX=u.clientX,p.lastY=u.clientY;let S=v.getBoundingClientRect(),y=e.getDims();e.onUpdateLive(Tt(e.getCrop(),l*(S.width>0?v.width/S.width:1),m*(S.height>0?v.height/S.height:1),y.width||v.width,y.height||v.height,v.width,v.height),v)}}
      @pointerup=${h}
      @pointercancel=${h}
      @lostpointercapture=${h}
      @keydown=${u=>{if(n)return;let v=u.currentTarget;if(u.key==="Home"||u.key==="0"){u.preventDefault(),e.onUpdateLive({...Ae,zoom:e.getCrop().zoom},v),e.onCommit(v),t.announcePolite(t.t("photo_edit.crop_centered"));return}let p=u.shiftKey?24:8,l=u.key==="ArrowLeft"?p:u.key==="ArrowRight"?-p:0,m=u.key==="ArrowUp"?p:u.key==="ArrowDown"?-p:0;if(l===0&&m===0)return;u.preventDefault();let S=e.getDims(),y=Tt(e.getCrop(),l,m,S.width,S.height,v.width,v.height);e.onUpdateLive(y,v),e.onCommit(v),t.announcePolite(t.t("photo_edit.crop_panned",{x:Math.round(y.x*100),y:Math.round(y.y*100)}))}}
      class="crop-canvas ${o==="round"?"round":""}"
    ></canvas>
    <p id=${e.hintId} class="row-description">${t.t("photo_edit.crop_hint")}</p>
    <div class="crop-controls-row">
      <div class="crop-zoom-control">
        <label for=${e.zoomId}>${t.t("photo_edit.zoom_label")}</label>
        <input
          type="range"
          id=${e.zoomId}
          min="1"
          max="3"
          step="0.05"
          aria-valuetext=${C(c)}
          ?disabled=${n}
          .value=${C(String(d.zoom))}
          @input=${u=>{let v=u.currentTarget,p=$o({...e.getCrop(),zoom:Number(v.value)||1}),l=`${R(p.zoom,t.hass,2,2)}\xD7`;v.setAttribute("aria-valuetext",l);let m=v.parentElement?.querySelector(".kv-value");m&&(m.textContent=l),e.onUpdateLive(p,v)}}
          @change=${u=>e.onCommit(u.currentTarget)}
        />
        <span class="kv-value" .textContent=${C(c)}></span>
      </div>
      <button type="button" id=${e.resetId} ?disabled=${n} @click=${e.onReset} class="btn btn-text btn-compact">
        ${t.t("photo_edit.reset_crop")}
      </button>
    </div>`}function Wa(e,t){let o=e.photoUploadModal,n=!!(o.uploading||o.creatingCollection),i=e.state?.photo_collections||[],d=o.files[o.activeIndex]||o.files[0]||null,f=tt(o.previewAspect),h=y=>{if(!d)return;let b=e.photoUploadModal.files.map((M,q)=>q===e.photoUploadModal.activeIndex?{...M,...y}:M);e.photoUploadModal={...e.photoUploadModal,files:b},e.host.requestUpdate()},c=(y,b)=>{let M=e.photoUploadModal.files[e.photoUploadModal.activeIndex]||e.photoUploadModal.files[0];if(!M)return;M.crop=y;let q=mt(b);q?qe(q,e,!0):h({crop:y})},u=y=>{let b=e.photoUploadModal.files[e.photoUploadModal.activeIndex]||e.photoUploadModal.files[0];if(!b)return;let M=mt(y);M&&(qt(e),gt(M,e)),h({crop:{...b.crop}})},v=y=>{y.currentTarget?.closest(".dialog-body")?.querySelector("#input-photo-upload-files")?.click()},p=y=>{y.preventDefault(),e.photoUploadModal.draggingFiles||(e.photoUploadModal={...e.photoUploadModal,draggingFiles:!0},e.host.requestUpdate())},l=()=>{e.photoUploadModal.draggingFiles&&(e.photoUploadModal={...e.photoUploadModal,draggingFiles:!1},e.host.requestUpdate())},m=y=>{y.preventDefault();let b=y;e.photoUploadModal={...e.photoUploadModal,draggingFiles:!1},b.dataTransfer?.files?.length?e.entity.stageUploadFiles(b.dataTransfer.files):e.host.requestUpdate()},S=o.files.length===1?e.t("photo_upload.upload_all_one"):e.t("photo_upload.upload_all_many",{count:R(o.files.length,e.hass,0)});return r`<div class="dialog-body">
    <div class="dialog-header-row">
      <h1 id="latter-photo-upload-title" class="dialog-title">${e.t("photo_upload.title")}</h1>
      ${o.files.length>0&&!o.uploading?r`<button type="button" id="btn-upload-add-more" @click=${v} class="btn btn-secondary btn-compact">${e.t("photo_upload.add_more")}</button>`:_}
    </div>
    <input
      type="file"
      id="input-photo-upload-files"
      tabindex="-1"
      accept="image/*"
      multiple
      aria-label=${e.t("photo_upload.choose_files")}
      @change=${y=>{let b=y.currentTarget;b.files?.length&&(e.entity.stageUploadFiles(b.files),b.value="")}}
      class="offscreen"
    />
    ${o.files.length===0?r`<button type="button" id="photo-upload-dropzone" @click=${v} @dragover=${p} @dragleave=${l} @drop=${m} class="crop-dropzone ${o.draggingFiles?"dragging":""}">
          <strong>${e.t("photo_upload.dropzone_title")}</strong>
          <span class="row-description">${e.t("photo_upload.dropzone_hint")}</span>
          <span class="btn btn-secondary btn-compact">${e.t("photo_upload.choose_files")}</span>
        </button>`:r`<div class="crop-stage-wrap" @dragover=${p} @dragleave=${l} @drop=${m}>
          ${ga({store:e,canvasId:"latter-upload-crop-canvas",hintId:"upload-crop-hint",zoomId:"upload-crop-zoom",resetId:"btn-upload-reset-crop",aspect:o.previewAspect,disabled:o.uploading,getCrop:()=>(e.photoUploadModal.files[e.photoUploadModal.activeIndex]||e.photoUploadModal.files[0])?.crop||{...Ae},getDims:()=>{let y=e.photoUploadModal.files[e.photoUploadModal.activeIndex]||e.photoUploadModal.files[0],b=y?.objectUrl?V.get(y.objectUrl):null;return{width:b?.naturalWidth||y?.width||f.width,height:b?.naturalHeight||y?.height||f.height}},onSelectAspect:y=>{e.photoUploadModal={...e.photoUploadModal,previewAspect:y},e.host.requestUpdate()},onUpdateLive:c,onCommit:u,onReset:()=>h({crop:{...Ae}})})}
        </div>
        <div class="stacked-field">
          <label for="upload-photo-name">${e.t("photo_edit.name_label")}</label>
          <input type="text" id="upload-photo-name" maxlength=${String(K.photo_name_max_len)} placeholder=${e.t("photo_edit.name_placeholder")} ?disabled=${o.uploading} .value=${H(d?.name||"")} @input=${y=>h({name:y.currentTarget.value})} />
        </div>
        ${o.files.length>1?r`<div class="crop-filmstrip" role="list">
              ${je(o.files,y=>y.id,(y,b)=>r`<div role="listitem" class="crop-filmstrip-item ${b===o.activeIndex?"active":""}">
                  <button type="button" aria-label=${e.t("photo_upload.select_staged_aria",{name:y.name})} aria-current=${b===o.activeIndex?"true":_} ?disabled=${o.uploading} @click=${()=>{e.photoUploadModal={...e.photoUploadModal,activeIndex:b},e.host.requestUpdate()}} class="crop-filmstrip-btn">
                    <img id=${`latter-upload-thumb-${y.id}`} src=${y.objectUrl} loading="lazy" decoding="async" width="56" height="56" alt="" class="crop-filmstrip-thumb" />
                  </button>
                  ${o.uploading?_:r`<button type="button" aria-label=${e.t("photo_upload.remove_staged_aria",{name:y.name})} @click=${()=>e.entity.removeStagedUpload(b)} class="crop-filmstrip-remove">×</button>`}
                </div>`)}
            </div>`:_}
        <div class="stacked-field">
          <label for="upload-photo-collection">${e.t("photo_upload.collection_label")}</label>
          <div class="input-action-row">
            <select id="upload-photo-collection" ?disabled=${n} .value=${C(o.collectionId)} @change=${y=>{e.photoUploadModal={...e.photoUploadModal,collectionId:y.currentTarget.value},e.host.requestUpdate()}}>
              <option value="" .selected=${C(!o.collectionId)}>${e.t("photo_upload.no_collection")}</option>
              ${i.map(y=>r`<option value=${y.id} .selected=${C(o.collectionId===y.id)}>${y.name}</option>`)}
            </select>
            ${o.newCollectionOpen?_:r`<button type="button" id="btn-upload-new-collection" ?disabled=${n} @click=${()=>{e.photoUploadModal={...e.photoUploadModal,newCollectionOpen:!0,newCollectionName:""},e.host.requestUpdate()}} class="btn btn-secondary btn-compact">${e.t("photos.new_collection_btn")}</button>`}
          </div>
          ${o.newCollectionOpen?r`<div class="input-action-row">
                <input
                  type="text"
                  id="input-upload-new-collection-name"
                  maxlength=${String(K.photo_collection_name_max_len)}
                  aria-label=${e.t("photos.new_collection_btn")}
                  placeholder=${e.t("photos.new_collection_placeholder")}
                  ?disabled=${n}
                  .value=${H(o.newCollectionName)}
                  @input=${y=>{e.photoUploadModal={...e.photoUploadModal,newCollectionName:y.currentTarget.value},e.host.requestUpdate()}}
                  @keydown=${y=>{se(y)?(y.preventDefault(),e.entity.createUploadCollection()):y.key==="Escape"&&(y.preventDefault(),y.stopPropagation(),e.photoUploadModal={...e.photoUploadModal,newCollectionOpen:!1,newCollectionName:""},e.host.requestUpdate())}}
                />
                <button type="button" id="btn-upload-create-collection" ?disabled=${n||!o.newCollectionName.trim()} @click=${()=>{e.entity.createUploadCollection()}} class="btn btn-secondary btn-compact">${e.t("photos.create_collection")}</button>
                <button type="button" id="btn-upload-cancel-collection" ?disabled=${n} @click=${()=>{e.photoUploadModal={...e.photoUploadModal,newCollectionOpen:!1,newCollectionName:""},e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.cancel")}</button>
              </div>`:_}
        </div>
        ${o.uploading?r`<div class="stack">
              <div class="photo-upload-status"><span>${e.t("photo_upload.uploading_progress",{current:R(o.currentIndex,e.hass,0),total:R(o.totalCount||o.files.length,e.hass,0),percent:R(o.currentPercent,e.hass,0)})}</span></div>
              <progress aria-label=${e.t("wp_gallery.upload_progress_aria")} max="100" value=${String(o.currentPercent)} class="upload-progress"></progress>
            </div>`:_}`}
    <div class="dialog-actions">
      <button type="button" ?disabled=${n} @click=${t} class="btn btn-secondary">${e.t("action.cancel")}</button>
      <button type="button" id="btn-upload-submit-all" ?disabled=${n||o.files.length===0||!e.can("photos.write")} @click=${()=>{e.entity.uploadAllStagedPhotos()}} class="btn btn-primary">
        ${o.uploading?e.t("wp_gallery.uploading"):S}
      </button>
    </div>
  </div>`}function ma(e){let t=e.photoUploadModal,o=!!(t.uploading||t.creatingCollection);ua(Ua,e,t.open?new Set(t.files.map(i=>i.objectUrl).filter(Boolean)):new Set);let n=()=>{e.photoUploadModal.open&&!e.photoUploadModal.uploading&&!e.photoUploadModal.creatingCollection&&e.entity.closePhotoUploadModal()};return W({id:"latter-photo-upload-modal",dialogClass:"photo-dialog",open:t.open,suspended:e.confirmModal.open,busy:o,labelledBy:"latter-photo-upload-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:n,onAfterOpenSync:()=>{e.host.shadowRoot&&pa(e.host.shadowRoot,e)},body:t.open?Wa(e,n):_})}function Fa(e,t){let o=e.photoEditModal,n=o.photo??e.photoKnownMetaCache.get(o.photoId)??null,i=!n,d=n?ko(n):!1,f=e.state?.photo_collections||[],h=!i&&!d&&f.length===0,c=tt(o.previewAspect),u=(p,l)=>{e.photoEditModal={...e.photoEditModal,crop:p};let m=mt(l);m?qe(m,e,!0):e.host.requestUpdate()},v=p=>{let l=mt(p);l&&(qt(e),gt(l,e)),e.host.requestUpdate()};return r`<div class="dialog-body">
    <div class="dialog-header-row">
      <h1 id="latter-photo-edit-title" class="dialog-title">${e.t("photo_edit.title")}</h1>
      ${n?.width&&n?.height?r`<span class="chip">${e.t("photo_edit.dimensions_meta",{width:R(n.width,e.hass,0),height:R(n.height,e.hass,0)})}</span>`:_}
    </div>
    ${i?r`<div role="alert" class="alert alert-warning"><div class="alert-body"><span>${e.t("photo_edit.vanished")}</span></div></div>`:d?r`<div class="crop-stage-wrap">
              ${ga({store:e,canvasId:"latter-edit-crop-canvas",hintId:"edit-crop-hint",zoomId:"edit-crop-zoom",resetId:"btn-edit-reset-crop",aspect:o.previewAspect,disabled:o.busy,getCrop:()=>e.photoEditModal.crop,getDims:()=>{let p=n?.orig_url||n?.thumb_url||"",l=p?V.get(p):null;return{width:l?.naturalWidth||n?.width||c.width,height:l?.naturalHeight||n?.height||c.height}},onSelectAspect:p=>{e.photoEditModal={...e.photoEditModal,previewAspect:p},e.host.requestUpdate()},onUpdateLive:u,onCommit:v,onReset:()=>{e.photoEditModal={...e.photoEditModal,crop:{...Ae}},e.host.requestUpdate()}})}
            </div>
            <div class="stacked-field">
              <label for="edit-photo-name">${e.t("photo_edit.name_label")}</label>
              <input type="text" id="edit-photo-name" maxlength=${String(K.photo_name_max_len)} placeholder=${e.t("photo_edit.name_placeholder")} ?disabled=${o.busy} .value=${H(o.name)} @input=${p=>{e.photoEditModal={...e.photoEditModal,name:p.currentTarget.value}}} />
            </div>`:r`<div class="photo-pool-preview">
            ${n?.thumb_url?r`<img src=${n.thumb_url} alt=${n.name||n.id} class="photo-pool-thumb" />`:_}
            <div class="photo-pool-info">
              <span class="photo-pool-title">${n?.name||o.photoId}</span>
              <span class="photo-pool-meta">${e.t("wp_gallery.builtin")}</span>
            </div>
          </div>`}
    ${n?.media_source_path?r`<p class="help-text">${e.t("photo_edit.source_media",{path:n.media_source_path})}</p>`:_}
    ${i?_:r`<div class="stacked-field">
          <span class="field-label">${e.t("photo_edit.collections_label")}</span>
          ${f.length>0?r`<div role="group" aria-label=${e.t("photo_edit.collections_label")} class="pill-list">
                ${f.map(p=>{let l=o.collections.includes(p.id);return r`<span class="pill ${l?"enabled":""}">
                    <button type="button" aria-pressed=${l?"true":"false"} ?disabled=${o.busy} @click=${()=>{e.photoEditModal={...e.photoEditModal,collections:l?o.collections.filter(m=>m!==p.id):[...o.collections,p.id]},e.host.requestUpdate()}} class="pill-toggle">${p.name}</button>
                  </span>`})}
              </div>`:r`<p class="row-description">${e.t("photo_edit.collections_empty")}</p>`}
        </div>`}
    <div class="dialog-actions ${d?"with-secondary":""}">
      ${d?r`<button type="button" id="btn-edit-delete-photo" ?disabled=${o.busy||!e.can("photos.write")} @click=${()=>{let p=o.photoId,l=o.name||n?.name||p;t(),e.entity.requestDeletePhoto(p,l)}} class="btn btn-danger">${e.t("action.delete")}</button>`:_}
      <div class="dialog-actions-end">
        <button type="button" ?disabled=${o.busy} @click=${t} class="btn btn-secondary">${i?e.t("action.close"):e.t("action.cancel")}</button>
        ${i?_:r`<button type="button" id="btn-edit-save-photo" ?disabled=${o.busy||h||!e.can("photos.write")} @click=${()=>{e.entity.savePhotoEditModal()}} class="btn btn-primary">${e.t("action.save")}</button>`}
      </div>
    </div>
  </div>`}function ba(e){let t=e.photoEditModal,o=!!(t.open&&t.photoId),n=new Set;o&&(t.photo?.orig_url&&n.add(t.photo.orig_url),t.photo?.thumb_url&&n.add(t.photo.thumb_url)),ua(Ha,e,n);let i=()=>{e.photoEditModal.open&&!e.photoEditModal.busy&&e.entity.closePhotoEditModal()};return W({id:"latter-photo-edit-modal",dialogClass:"photo-dialog",open:o,suspended:e.confirmModal.open,busy:t.busy,labelledBy:"latter-photo-edit-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:i,onAfterOpenSync:()=>{e.host.shadowRoot&&pa(e.host.shadowRoot,e)},body:o?Fa(e,i):_})}var Ka=120,Ga=[];function ja(e,t,o){return vo(e,t,o)}var Bt=new WeakMap;function Wt(e){let t=Bt.get(e);t&&(t.rafId!==null&&typeof cancelAnimationFrame=="function"&&cancelAnimationFrame(t.rafId),t.rafId=null,t.pendingHex=null),e.cancelTransientTimer("shortcut_custom_color_raf")}function ha(e,t,o,n,i){if(!e)return;for(let f of e.querySelectorAll(".span-matrix-cell"))f.classList.toggle("is-preview",n&&Number(f.dataset.spanW||0)<=t&&Number(f.dataset.spanH||0)<=o);let d=e.closest(".shortcut-span-field")?.querySelector("#shortcut-tile-size-badge");d&&(d.textContent=i)}var bt=new WeakMap;function Be(e){let t=bt.get(e);t&&(t.timer!==null&&(clearTimeout(t.timer),t.timer=null),t.committedQuery=e.shortcutModal.iconSearch),e.cancelTransientTimer("shortcut_icon_search")}function Ya(e,t,o=Ka){let n=bt.get(e);n||(n={timer:null,committedQuery:e.shortcutModal.iconSearch},bt.set(e,n)),e.shortcutModal={...e.shortcutModal,iconSearch:t},e.cancelTransientTimer("shortcut_icon_search"),n.timer!==null&&clearTimeout(n.timer),n.timer=setTimeout(()=>{n.timer=null,n.committedQuery=e.shortcutModal.iconSearch,e.cancelTransientTimer("shortcut_icon_search"),e.shortcutModal.open&&e.host.isConnected!==!1&&e.host.requestUpdate()},o),e.registerTransientTimer("shortcut_icon_search",()=>Be(e))}var va=[{value:"all",labelKey:"dialogs.sc_icon_style_all"},{value:"solid",labelKey:"dialogs.sc_icon_style_solid"},{value:"outline",labelKey:"dialogs.sc_icon_style_outline"}],Xa={glass:"dialogs.sc_badge_style_glass",inverted:"dialogs.sc_badge_style_inverted"},Va={default:"dialogs.sc_accent_default",primary:"dialogs.sc_accent_primary",gold:"dialogs.sc_accent_gold",green:"dialogs.sc_accent_green",red:"dialogs.sc_accent_red",orange:"dialogs.sc_accent_orange"},fe=null;function Za(e,t){let o=String(e||"").trim().toLowerCase(),n=Co();if(fe&&fe.queryKey===o&&fe.styleFilter===t&&fe.loaded===n)return{items:fe.items,totalMatches:fe.totalMatches};let i=Eo(e,120,t);return fe={queryKey:o,styleFilter:t,loaded:n,items:i.items,totalMatches:i.totalMatches},i}function Qa(e){let t=(e.startsWith("mdi:")?e.slice(4):e).replace(/[-_]+/g," ").trim();return t?`${t.charAt(0).toUpperCase()}${t.slice(1)} (${e})`:e}function Ja(e,t){let o=e.shortcutModal,n=t??(()=>e.shortcutModal.open&&e.entity.closeShortcutModal()),i=o.listKey==="dock_items",d=e.t(o.editIndex!==null?i?"dialogs.sc_edit_dock":"dialogs.sc_edit_pinned":i?"dialogs.sc_add_dock":"dialogs.sc_add_pinned"),f=e.state?.capabilities,h=ft.filter(s=>!(!i&&s.dockOnly)&&!(i&&Qt.includes(s.token))&&Ve(s,f)),c=[];for(let s of h){let w=s.group||"Apps",I=c.find(z=>z.group===w);I?I.items.push(s):c.push({group:w,items:[s]})}let u=o.kind==="route",v=!i&&o.kind==="page",p=!u&&!v,l=i?null:fo(f),m=i?[]:e.entity.getPinnedItems(),S=i?{}:e.entity.getPinnedPageTitles(),y=l?Je(m,l.cols,l.rows):null,b=l?ze(m,l.cols,l.rows,0,S):1,M=l?Math.min(ke,Math.max(ze(m,l.cols,l.rows,e.pinnedExtraPages,S),o.tilePage+1,o.pageTarget+1)):1,q=Array.from({length:M},(s,w)=>w),L=Math.max(0,Math.min(M-1,Math.trunc(o.pageTarget||0))),j=e.state?.catalog?.shortcut_entities??Ga,P=p?ho(j):[],F=p?ja(j,o.entityDomainFilter,s=>Ge(e.hass,s)):[],Q=p&&o.entityTarget&&j.find(s=>s.id===o.entityTarget)||null,_e=Q?Q.domain:o.entityTarget.split(".",1)[0]||"",ye=p?ot[_e]||[]:[],k=h.some(s=>s.token===o.routeTarget)?o.routeTarget:h[0]?.token||o.routeTarget,Y=h.find(s=>s.token===k)||ft.find(s=>s.token===k),D=s=>{let w=S[String(s)];return w?e.t("dialogs.sc_page_titled_option",{page:s+1,title:w}):e.t("dialogs.pinned_page_slot",{page:s+1})},$e=u?Y?.label||e.t("dialogs.sc_default_shortcut"):v?S[String(L)]||e.t("dialogs.pinned_page_slot",{page:L+1}):Q?.name||o.entityTarget||e.t("dialogs.sc_default_entity_action"),Me=u?at[k]||"mdi:apps":v?"mdi:folder-open":Q?.icon||"mdi:flash",te=bt.get(e),Te=te&&te.timer!==null?te.committedQuery:o.iconSearch;te&&te.timer===null&&(te.committedQuery=o.iconSearch);let le=Xe(o.icon),We=Xe(Te),Fe=le||(Ct(We)?We:Me),ht=Te.trim().length>0,{items:pe,totalMatches:re}=Za(Te,o.iconStyleFilter),Ne=R(7447,e.hass,0),vt=Ze(o.badgeStyle,o.accent),Ce=va.map(s=>s.value),Ke=_t.map(s=>s.token),Ee=o.badgeStyle==="inverted"?"inverted":"glass",Pe=e.state?.system_config?.custom_colors||[],ue=[...yt.map(s=>s.token),...Pe.map(s=>s.hex.toUpperCase())],oe=o.accent||"default",a=ue.includes(oe),g=Re(o.accent)?me(o.accent):"",$=s=>{Be(e),e.shortcutModal={...e.shortcutModal,iconStyleFilter:s},e.host.requestUpdate()},T=s=>{let w=s==="inverted"?"inverted":"";e.shortcutModal={...e.shortcutModal,badgeStyle:w},e.host.requestUpdate()},x=s=>{let w=s==="default"?"":me(s)||s;e.shortcutModal={...e.shortcutModal,accent:w},e.host.requestUpdate()},A=s=>{let w=Pe.findIndex(I=>I.hex.toUpperCase()===s.toUpperCase());return w>=0?`#shortcut-accent-custom-${w}`:`#shortcut-accent-${s||"default"}`},N=!i&&!v&&M<2,O=i||N?["route","entity"]:["route","entity","page"],E=(s,w)=>{e.shortcutModal={...e.shortcutModal,kind:s},e.host.requestUpdate(),w&&requestAnimationFrame(()=>w.focus())},we=s=>{if(s.key!=="ArrowLeft"&&s.key!=="ArrowRight"&&s.key!=="Home"&&s.key!=="End")return;s.preventDefault();let w=s.currentTarget.parentElement,z=!!w&&typeof getComputedStyle=="function"&&getComputedStyle(w).direction==="rtl"?-1:1,G=Math.max(0,O.indexOf(o.kind)),de=s.key==="Home"?0:s.key==="End"?O.length-1:(G+(s.key==="ArrowRight"?z:-z)+O.length)%O.length,Ie=O[de]??"route";E(Ie,w?.querySelector(`#shortcut-tab-${Ie}`))};return r`<div class="dialog-body">
    <h1 id="latter-shortcut-title" class="dialog-title">${d}</h1>
    <div role="tablist" aria-label=${e.t("dialogs.sc_type_aria")} class="scope-tabs">
      <button type="button" id="shortcut-tab-route" role="tab" aria-selected=${u?"true":"false"} aria-controls="shortcut-tabpanel" tabindex=${u?"0":"-1"} @click=${()=>E("route")} @keydown=${we} class="scope-tab ${u?"active":""}">
        ${i?e.t("dialogs.sc_tab_subpage"):e.t("dialogs.sc_tab_app_page")}
      </button>
      <button type="button" id="shortcut-tab-entity" role="tab" aria-selected=${p?"true":"false"} aria-controls="shortcut-tabpanel" tabindex=${p?"0":"-1"} @click=${()=>E("entity")} @keydown=${we} class="scope-tab ${p?"active":""}">
        ${e.t("dialogs.sc_tab_entity")}
      </button>
      ${i?_:r`<button type="button" id="shortcut-tab-page" role="tab" aria-selected=${v?"true":"false"} aria-controls="shortcut-tabpanel" tabindex=${v?"0":"-1"} ?disabled=${N} title=${N?e.t("dialogs.page_jump_needs_two_pages"):_} @click=${()=>!N&&E("page")} @keydown=${we} class="scope-tab ${v?"active":""}">
            ${e.t("dialogs.sc_tab_page")}
          </button>`}
    </div>
    ${!i&&M<2?r`<p class="row-description">${e.t("dialogs.page_jump_needs_two_pages")}</p>`:_}

    <div id="shortcut-tabpanel" role="tabpanel" aria-labelledby=${u?"shortcut-tab-route":v?"shortcut-tab-page":"shortcut-tab-entity"} class="stack">
      ${u?r`<div class="stacked-field">
            <label for="shortcut-route-select">${i?e.t("dialogs.sc_target_subpage"):e.t("dialogs.sc_target_app_page")}</label>
            <select id="shortcut-route-select" .value=${C(k)} @change=${s=>{e.shortcutModal={...e.shortcutModal,routeTarget:s.currentTarget.value},e.host.requestUpdate()}}>
              ${c.map(s=>r`<optgroup label=${s.group}>${s.items.map(w=>r`<option value=${w.token} .selected=${C(w.token===k)}>${w.label}</option>`)}</optgroup>`)}
            </select>
          </div>`:v?r`<div class="stacked-field">
              <label for="shortcut-page-target-select">${e.t("dialogs.sc_target_page_label")}</label>
              <select id="shortcut-page-target-select" .value=${C(String(L))} @change=${s=>{e.shortcutModal={...e.shortcutModal,pageTarget:Math.max(0,Math.min(M-1,Number(s.currentTarget.value)||0))},e.host.requestUpdate()}}>
                ${q.map(s=>r`<option value=${String(s)} .selected=${C(s===L)}>${D(s)}</option>`)}
              </select>
            </div>`:r`<div class="stacked-field">
              <label for="shortcut-domain-filter">${e.t("dialogs.sc_domain_filter")}</label>
              <select
                id="shortcut-domain-filter"
                .value=${C(o.entityDomainFilter)}
                @change=${s=>{let w=s.currentTarget.value,I=j.filter(de=>w==="all"||de.domain===w),z=I.some(de=>de.id===o.entityTarget)?o.entityTarget:I[0]?.id||"",G=ot[z.split(".",1)[0]||w]?.[0]?.action||"";e.shortcutModal={...e.shortcutModal,entityDomainFilter:w,entityTarget:z,action:G,confirm:G==="none"||G==="inspect"?!1:o.confirm},e.host.requestUpdate()}}
              >
                <option value="all" .selected=${C(o.entityDomainFilter==="all")}>${e.t("dialogs.sc_all_domains")}</option>
                ${P.map(s=>r`<option value=${s} .selected=${C(s===o.entityDomainFilter)}>${Mo(s,w=>e.t(w))}</option>`)}
              </select>
            </div>
            <div class="stacked-field">
              <span class="field-label">${e.t("dialogs.shortcut_entity_label")}</span>
              ${Do({id:"shortcut-entity-select",value:o.entityTarget,options:F,ariaLabel:e.t("dialogs.shortcut_entity_label"),placeholder:e.t("combobox.placeholder"),allowClear:!1,host:e.host,overlay:e.localeOverlay,onChange:s=>{let w=ot[s.split(".",1)[0]||""]||[],I=w.some(z=>z.action===o.action)?o.action:w[0]?.action||"";e.shortcutModal={...e.shortcutModal,entityTarget:s,action:I,confirm:I==="none"||I==="inspect"?!1:o.confirm},e.host.requestUpdate()}})}
            </div>
            <div class="stacked-field">
              <label for="shortcut-action-select">${e.t("dialogs.sc_action_label")}</label>
              <select id="shortcut-action-select" .value=${C(o.action)} @change=${s=>{let w=s.currentTarget.value;e.shortcutModal={...e.shortcutModal,action:w,confirm:w==="none"||w==="inspect"?!1:o.confirm},e.host.requestUpdate()}}>
                ${ye.map(s=>r`<option value=${s.action} .selected=${C(s.action===o.action)}>${e.t(s.labelKey)}</option>`)}
              </select>
            </div>
            ${o.action==="none"||o.action==="inspect"?_:be({id:"shortcut-confirm-switch",label:e.t("dialogs.sc_confirm_label"),description:i?e.t("dialogs.sc_confirm_dock_desc"):e.t("dialogs.sc_confirm_pinned_desc"),checked:o.confirm,onChange:s=>{e.shortcutModal={...e.shortcutModal,confirm:s},e.host.requestUpdate()}})}`}
    </div>

    <div class="stacked-field">
      <label for="shortcut-label-input">${e.t("dialogs.sc_custom_label")}</label>
      <input type="text" id="shortcut-label-input" maxlength=${String(Vt)} placeholder=${$e} .value=${H(o.label)} @input=${s=>{e.shortcutModal={...e.shortcutModal,label:s.currentTarget.value}}} />
    </div>

    <div class="stacked-field">
      <label for="shortcut-icon-input">${e.t("dialogs.sc_icon_label")}</label>
      <div class="shortcut-icon-row">
        <span id="shortcut-icon-preview" class=${vt} style=${Qe(o.accent)||_} aria-hidden="true">
          <ha-icon .icon=${Fe} aria-hidden="true"></ha-icon>
        </span>
        <input type="text" id="shortcut-icon-input" placeholder=${e.t("dialogs.sc_icon_search_placeholder",{total:Ne})} .value=${H(o.iconSearch)} @input=${s=>Ya(e,s.currentTarget.value)} />
        ${o.icon||o.iconSearch?r`<button type="button" @click=${()=>{e.shortcutModal={...e.shortcutModal,icon:"",iconSearch:""},Be(e),e.host.requestUpdate()}} class="btn btn-text btn-compact">${e.t("action.default_icon")}</button>`:_}
      </div>
      <div class="shortcut-picker-bar">
        <p class="row-description shortcut-picker-status">
          ${le?e.t("dialogs.sc_icon_selected",{icon:le}):e.t("dialogs.sc_icon_default",{icon:Me})}
          •
          ${ht?re===0?e.t("dialogs.sc_icon_no_matches"):re>pe.length?e.t("dialogs.sc_icon_showing_subset",{shown:R(pe.length,e.hass,0),total:R(re,e.hass,0)}):re===1?e.t("dialogs.sc_icon_matches_one"):e.t("dialogs.sc_icon_matches_many",{count:R(re,e.hass,0)}):o.iconStyleFilter==="all"?e.t("dialogs.sc_icon_popular",{total:Ne}):e.t("dialogs.sc_icon_popular_filtered",{style:e.t(o.iconStyleFilter==="solid"?"dialogs.sc_icon_style_solid":"dialogs.sc_icon_style_outline").toLowerCase(),total:R(re,e.hass,0)})}
        </p>
        <div id="shortcut-icon-style-filter" role="radiogroup" aria-label=${e.t("dialogs.sc_icon_style_aria")} class="segmented shortcut-style-filter">
          ${va.map(s=>{let w=o.iconStyleFilter===s.value;return r`<button type="button" id=${`shortcut-icon-style-${s.value}`} role="radio" aria-checked=${w?"true":"false"} tabindex=${w?"0":"-1"} @click=${()=>$(s.value)} @keydown=${I=>ae(I,Ce,o.iconStyleFilter,$,z=>`#shortcut-icon-style-${z}`)}>${e.t(s.labelKey)}</button>`})}
        </div>
      </div>
      <div role="group" aria-label=${e.t("dialogs.sc_mdi_group_aria")} class="mdi-picker-grid">
        ${pe.map(s=>{let w=le===s;return r`<button type="button" title=${s} aria-label=${Qa(s)} aria-pressed=${w?"true":"false"} @click=${()=>{e.shortcutModal={...e.shortcutModal,icon:s},e.host.requestUpdate()}} class="mdi-picker-btn ${w?"selected":""}"><ha-icon .icon=${s} aria-hidden="true"></ha-icon></button>`})}
      </div>
    </div>

    <div class="stacked-field">
      <span id="shortcut-badge-style-label" class="field-label">${e.t("dialogs.sc_badge_style_label")}</span>
      <div id="shortcut-badge-style-group" role="radiogroup" aria-labelledby="shortcut-badge-style-label" class="segmented shortcut-badge-style">
        ${_t.map(s=>{let w=Ee===s.token,I=Xa[s.token];return r`<button type="button" id=${`shortcut-badge-style-${s.token}`} role="radio" aria-checked=${w?"true":"false"} tabindex=${w?"0":"-1"} @click=${()=>T(s.token)} @keydown=${z=>ae(z,Ke,Ee,T,G=>`#shortcut-badge-style-${G||"default"}`)}>${I?e.t(I):s.label}</button>`})}
      </div>
    </div>

    <div class="stacked-field">
      <span id="shortcut-accent-label" class="field-label">${e.t("dialogs.sc_accent_label")}</span>
      <div id="shortcut-accent-group" role="radiogroup" aria-labelledby="shortcut-accent-label" class="shortcut-accent-pills">
        ${yt.map((s,w)=>{let I=oe===s.token,z=Va[s.token];return r`<button type="button" id=${`shortcut-accent-${s.token}`} role="radio" aria-checked=${I?"true":"false"} tabindex=${I||!a&&w===0?"0":"-1"} @click=${()=>x(s.token)} @keydown=${G=>ae(G,ue,a?oe:"default",x,A)} class="accent-pill-btn">
            <span class=${`accent-swatch-dot swatch-${s.token}`} aria-hidden="true"></span>
            <span>${z?e.t(z):s.label}</span>
          </button>`})}
        ${Pe.map((s,w)=>{let I=s.hex.toUpperCase(),z=oe===I;return r`<button type="button" id=${`shortcut-accent-custom-${w}`} role="radio" aria-checked=${z?"true":"false"} tabindex=${z?"0":"-1"} @click=${()=>x(I)} @keydown=${G=>ae(G,ue,a?oe:"default",x,A)} class="accent-pill-btn">
            <span class="accent-swatch-dot swatch-custom" style="--swatch-color: ${I};" aria-hidden="true"></span>
            <span>${s.name}</span>
          </button>`})}
      </div>
      <div class="shortcut-custom-accent-row">
        <label for="shortcut-custom-color-hex" class="field-label">${e.t("dialogs.sc_accent_custom_label")}</label>
        <input
          type="color"
          id="shortcut-custom-color-input"
          aria-label=${e.t("dialogs.sc_accent_custom_picker_aria")}
          .value=${C(g||"#38bdf8")}
          @input=${s=>{let w=me(s.currentTarget.value);if(!w)return;let I=Bt.get(e);if(I||(I={rafId:null,pendingHex:null},Bt.set(e,I)),w!==(I.pendingHex??e.shortcutModal.accent)&&(I.pendingHex=w,I.rafId===null)){let z=()=>{I.rafId=null;let G=I.pendingHex;I.pendingHex=null,e.cancelTransientTimer("shortcut_custom_color_raf"),G&&e.shortcutModal.open&&e.host.isConnected!==!1&&x(G)};typeof requestAnimationFrame=="function"?(e.registerTransientTimer("shortcut_custom_color_raf",()=>Wt(e)),I.rafId=requestAnimationFrame(z)):z()}}}
          @change=${s=>{Wt(e);let w=me(s.currentTarget.value);w&&x(w)}}
        />
        <input
          type="text"
          id="shortcut-custom-color-hex"
          maxlength="7"
          placeholder="#38BDF8"
          aria-label=${e.t("dialogs.sc_accent_custom_hex_aria")}
          .value=${H(g)}
          @input=${s=>{let w=me(s.currentTarget.value.trim());w&&x(w)}}
          @change=${s=>{let w=s.currentTarget,I=w.value.trim();if(!I&&Re(e.shortcutModal.accent)){x("default");return}let z=me(I);z?x(z):w.value=g}}
        />
      </div>
    </div>

    ${!i&&l!==null&&y!==null?(()=>{let s=Math.max(1,Math.min(l.cols,o.tileColSpan||1)),w=Math.max(1,Math.min(l.rows,o.tileRowSpan||1)),I=o.editIndex!==null?o.editIndex:-1,z=(U,B)=>o.tileCol===null||o.tileRow===null||Le(y,I,o.tilePage,o.tileCol,o.tileRow,U,B,l.cols,l.rows)||Le(y,I,o.tilePage,Math.min(o.tileCol,l.cols-U),Math.min(o.tileRow,l.rows-B),U,B,l.cols,l.rows),G=[];for(let U=1;U<=l.rows;U+=1)for(let B=1;B<=l.cols;B+=1)G.push({w:B,h:U});let de=e.t("dialogs.sc_tile_size_badge",{cols:s,rows:w}),Ie=U=>ha(U.currentTarget.closest("#shortcut-span-matrix"),s,w,!1,de),Ft=(U,B,J)=>ha(U.currentTarget.closest("#shortcut-span-matrix"),B,J,!0,e.t("dialogs.sc_tile_size_badge",{cols:B,rows:J}));return r`<div class="shortcut-tile-layout">
            <span class="field-label">${e.t("dialogs.sc_tile_layout_label")}</span>
            <div class="shortcut-tile-layout-row">
              <div class="stacked-field shortcut-span-field">
                <div class="shortcut-span-header">
                  <span id="shortcut-tile-size-label" class="field-label">${e.t("dialogs.sc_tile_size_label")}</span>
                  <span id="shortcut-tile-size-badge" class="chip">${de}</span>
                </div>
                <div id="shortcut-span-matrix" role="group" aria-label=${e.t("dialogs.sc_tile_size_aria",{cols:l.cols,rows:l.rows})} style="--grid-cols: ${l.cols}; --grid-rows: ${l.rows};" @mouseleave=${Ie} class="span-matrix">
                  ${G.map(({w:U,h:B})=>r`<button
                    type="button"
                    data-span-w=${String(U)}
                    data-span-h=${String(B)}
                    aria-label=${e.t("dialogs.sc_tile_size_cell_aria",{cols:U,rows:B})}
                    aria-pressed=${U===s&&B===w?"true":"false"}
                    @mouseenter=${J=>Ft(J,U,B)}
                    @focus=${J=>Ft(J,U,B)}
                    @blur=${Ie}
                    @click=${()=>{e.shortcutModal={...e.shortcutModal,tileColSpan:U,tileRowSpan:B},e.host.requestUpdate()}}
                    class="span-matrix-cell${U<=s&&B<=w?" selected":""}${z(U,B)?"":" would-reflow"}"
                  ></button>`)}
                </div>
                ${z(s,w)?_:r`<p class="row-description">${e.t("dialogs.sc_span_reflow_hint")}</p>`}
              </div>

              <div class="stacked-field shortcut-page-field">
                <label for="shortcut-page-select">${e.t("dialogs.sc_page_label")}</label>
                <select
                  id="shortcut-page-select"
                  .value=${C(String(o.tilePage))}
                  @change=${U=>{let B=U.currentTarget.value;if(B==="__new__"){let J=M;e.pinnedExtraPages=Math.max(e.pinnedExtraPages,J-b+1),e.shortcutModal={...e.shortcutModal,tilePage:J,tileCol:null,tileRow:null}}else{let J=Math.max(0,Math.min(M-1,Number(B)||0)),Nt=J!==o.tilePage;e.shortcutModal={...e.shortcutModal,tilePage:J,tileCol:Nt?null:o.tileCol,tileRow:Nt?null:o.tileRow}}e.host.requestUpdate()}}
                >
                  ${q.map(U=>r`<option value=${String(U)} .selected=${C(U===o.tilePage)}>${D(U)}</option>`)}
                  ${M<ke?r`<option value="__new__" .selected=${C(!1)}>${e.t("dialogs.sc_page_new_option")}</option>`:_}
                </select>
              </div>
            </div>
          </div>`})():_}

    <div class="dialog-actions ${!i&&o.editIndex!==null?"with-secondary":""}">
      ${!i&&o.editIndex!==null?r`<button type="button" id="shortcut-duplicate-btn" ?disabled=${!e.can("devices.write")||m.length>=ce} @click=${()=>{let s=o.editIndex;if(s===null)return;let w=o.label.trim()||$e;n(),e.entity.duplicatePinnedTile(s),e.announcePolite(e.t("dialogs.pinned_duplicated_status",{item:w}))}} class="btn btn-secondary">${e.t("action.duplicate")}</button>`:_}
      <div class="dialog-actions-end">
        <button type="button" @click=${n} class="btn btn-secondary">${e.t("action.cancel")}</button>
        <button
          type="button"
          id="shortcut-save-btn"
          ?disabled=${!e.can("devices.write")}
          @click=${()=>{!e.shortcutModal.icon.trim()&&e.shortcutModal.iconSearch.trim()&&!Ct(Xe(e.shortcutModal.iconSearch))&&(Be(e),e.shortcutModal={...e.shortcutModal,iconSearch:""}),e.entity.saveShortcutModal()}}
          class="btn btn-primary"
        >
          ${e.t("action.save_shortcut")}
        </button>
      </div>
    </div>
  </div>`}function fa(e){let t=e.shortcutModal,o=()=>{e.shortcutModal.open&&e.entity.closeShortcutModal()};return t.open||(Be(e),Wt(e),bo()),W({id:"latter-shortcut-modal",dialogClass:"shortcut-dialog",open:!!t.open,suspended:e.confirmModal.open,labelledBy:"latter-shortcut-title",errorMessage:e.modalError,politeText:e.politeAnnouncement,assertiveText:e.assertiveAnnouncement,onRequestClose:o,body:t.open?Ja(e,o):_})}function qn(e){return Po(e),Et(e.host,"data",Ro),Et(e.host,"dialogs",nt),r`
    ${ea(e)}
    ${ta(e)}
    ${Jo(e)}
    ${oa(e)}
    ${Vo(e)}
    ${Bo(e)}
    ${fa(e)}
    ${ma(e)}
    ${ba(e)}
    ${aa(e)}
    ${na(e)}
  `}export{qn as renderAllStudioDialogs};

/*
 * 木戸表電子版：既存openRace()との互換アダプター
 * 既存HTML方式を維持し、構造化JSONだけレンダラーへフォールバックする。
 */
(function (global) {
  'use strict';
  function prepareRace(data) {
    if (!data || typeof data !== 'object') throw new Error('レースJSONが不正です');
    // Excel由来の色を反映する公開データは、HTMLスナップショットではなく
    // 構造化データから描画する。legacy HTMLを先に返すとsourceStylesが描画されない。
    const hasSourceStyles = Array.isArray(data.horses) && data.horses.some(h => {
      const styles = h && h.sourceStyles;
      const pedigreeStyles = h && h.pedigree && h.pedigree.sourceStyles;
      return (styles && typeof styles === 'object' && Object.keys(styles).length > 0) ||
        (pedigreeStyles && typeof pedigreeStyles === 'object' && Object.keys(pedigreeStyles).length > 0);
    });
    // sourceStyles が実データにある場合は preserveSourceColors フラグの有無に依存せず、
    // 色情報を描画できる構造化レンダラーを必ず使う。
    if ((data.render?.preserveSourceColors === true || hasSourceStyles) && data.race && Array.isArray(data.horses)) {
      if (!global.KidoStructuredRenderer || typeof global.KidoStructuredRenderer.renderRace !== 'function') {
        throw new Error('構造化レンダラーが読み込まれていません');
      }
      const html = global.KidoStructuredRenderer.renderRace(data, { applyTargetColors: true });
      if (typeof html !== 'string' || !html.includes('data-kido-structured-renderer="true"')) {
        throw new Error('構造化レンダラーの出力が不正です');
      }
      return { html, structured: true, source: 'structured-json-with-source-colors' };
    }
    if (typeof data.render?.html === 'string' && data.render.html.length) {
      return { html: data.render.html, structured: false, source: 'legacy-html' };
    }
    if (data.race && Array.isArray(data.horses)) {
      if (!global.KidoStructuredRenderer || typeof global.KidoStructuredRenderer.renderRace !== 'function') {
        throw new Error('構造化レンダラーが読み込まれていません');
      }
      const html = global.KidoStructuredRenderer.renderRace(data, {
        applyTargetColors: data.render?.preserveSourceColors === true
      });
      if (typeof html !== 'string' || !html.includes('data-kido-structured-renderer="true"')) {
        throw new Error('構造化レンダラーの出力が不正です');
      }
      return { html, structured: true, source: 'structured-json' };
    }
    throw new Error('対応していないレースJSON形式です');
  }
  global.KidoRaceRendererAdapter = { prepareRace };
})(window);

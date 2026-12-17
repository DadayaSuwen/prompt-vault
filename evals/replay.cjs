/* Synthetic fixture replay. No network and never evidence of model quality. */
module.exports = class ReplayProvider {
  id() { return 'fixture-replay'; }
  async callApi(_prompt, context) {
    const label = context?.prompt?.label;
    const value = context?.test?.metadata?.replay?.[label];
    if (typeof value !== 'string') return { error: 'missing fixture or prompt label' };
    return { output: value };
  }
};

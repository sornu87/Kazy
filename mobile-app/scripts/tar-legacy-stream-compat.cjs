/**
 * Compatibility bridge for Expo SDK 54's stream-based tar extraction.
 *
 * Expo CLI 54 pipes a Node Readable into tar.extract() as a Writable.
 * tar 8 expects { input } and returns a Promise instead. Keep tar 8's
 * security fixes and adapt only the legacy streaming call shape.
 */
'use strict';

const tar = require('tar');
const { Writable } = require('node:stream');

if (!tar || typeof tar.extract !== 'function') {
  throw new Error('Expected tar.extract export was not found');
}

const secureExtract = tar.extract;

tar.extract = function extractWithLegacyStreamSupport(options = {}, files) {
  if (options.file || options.input) {
    return secureExtract.call(this, options, files);
  }

  const chunks = [];
  return new Writable({
    write(chunk, encoding, callback) {
      chunks.push(Buffer.from(chunk));
      callback();
    },
    final(callback) {
      let input;
      try {
        input = Buffer.concat(chunks);
      } catch (error) {
        callback(error);
        return;
      }

      Promise.resolve()
        .then(() => secureExtract.call(tar, { ...options, input }, files))
        .then(() => callback(), callback);
    },
  });
};

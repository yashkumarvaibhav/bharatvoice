// Only tests install this synthetic microphone. No live device or speech service.
async function installMic(page) {
  await page.evaluate(() => {
    const context = new AudioContext()
    const destination = context.createMediaStreamDestination()
    const tone = context.createOscillator()
    const volume = context.createGain()
    volume.gain.value = 0
    tone.connect(volume).connect(destination)
    tone.start()
    window.fake = {context, destination, volume, tracks: [], mode: 'allow'}
    navigator.mediaDevices.getUserMedia = async () => {
      if (fake.mode === 'deny') throw new DOMException('Denied','NotAllowedError')
      await context.resume()
      const stream = destination.stream.clone()
      fake.tracks.push(stream.getAudioTracks()[0])
      if (fake.mode === 'pending') await new Promise(resolve => fake.release = resolve)
      return stream
    }
  })
}

function tone() {
  const data = new Int16Array(8000 * 6)
  for (let i = 0; i < data.length; i++) data[i] = 12000 * Math.sin(i * 0.3)
  return {rate: 8000, pcm: Buffer.from(data.buffer).toString('base64')}
}
module.exports = { installMic, tone }

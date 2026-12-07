export function notify(message: string) {
  const text = (message || '').trim()
  if (!text) return
  if (text.length > 18) {
    uni.showModal({
      title: '提示',
      content: text,
      showCancel: false,
      confirmColor: '#e11d48',
    })
    return
  }
  uni.showToast({ title: text, icon: 'none', duration: 2000 })
}

export function confirm(content: string, title = '请确认') {
  return new Promise<boolean>((resolve) => {
    uni.showModal({
      title,
      content,
      confirmColor: '#e11d48',
      success(res) {
        resolve(!!res.confirm)
      },
      fail() {
        resolve(false)
      },
    })
  })
}

export function copyText(data: string) {
  if (!data) return
  uni.setClipboardData({
    data,
    fail() {
      notify('复制失败，请长按手动复制')
    },
  })
}

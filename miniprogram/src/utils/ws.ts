import { wsOrigin } from './env'
import { getToken } from './storage'

export interface WsPacket {
  type: string
  data?: Record<string, any>
}

type Handler = (packet: WsPacket) => void

export class ChatSocket {
  task: any
  opened: boolean
  connecting: boolean
  manualClose: boolean
  hadOpened: boolean
  attempt: number
  heartbeat: ReturnType<typeof setInterval> | null
  reconnectTimer: ReturnType<typeof setTimeout> | null
  handlers: Record<string, Handler[]>

  constructor() {
    this.task = null
    this.opened = false
    this.connecting = false
    this.manualClose = false
    this.hadOpened = false
    this.attempt = 0
    this.heartbeat = null
    this.reconnectTimer = null
    this.handlers = {}
  }

  connect() {
    if (this.opened || this.connecting) return
    const token = getToken()
    if (!token) return
    this.manualClose = false
    this.connecting = true
    const url = `${wsOrigin()}/ws/chat?token=${encodeURIComponent(token)}`
    const ret: any = uni.connectSocket({
      url,
      complete() {},
    })
    if (ret && typeof ret.then === 'function') {
      ret
        .then((task: any) => this.bind(task))
        .catch(() => {
          this.connecting = false
          this.scheduleReconnect()
        })
      return
    }
    this.bind(ret)
  }

  disconnect() {
    this.manualClose = true
    this.stopHeartbeat()
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer)
      this.reconnectTimer = null
    }
    this.opened = false
    this.connecting = false
    try {
      if (this.task && this.task.close) this.task.close({})
    } catch (err) {
      /* ignore */
    }
    this.task = null
  }

  isOpen() {
    return this.opened
  }

  send(payload: Record<string, unknown>) {
    if (!this.opened || !this.task || !this.task.send) return false
    this.task.send({ data: JSON.stringify(payload) })
    return true
  }

  on(type: string, handler: Handler) {
    if (!this.handlers[type]) this.handlers[type] = []
    this.handlers[type].push(handler)
    return () => {
      this.handlers[type] = (this.handlers[type] || []).filter((fn) => fn !== handler)
    }
  }

  private bind(task: any) {
    if (!task || typeof task.onOpen !== 'function') {
      this.connecting = false
      this.scheduleReconnect()
      return
    }
    this.task = task
    task.onOpen(() => {
      const reconnect = this.hadOpened
      this.connecting = false
      this.opened = true
      this.hadOpened = true
      this.attempt = 0
      this.startHeartbeat()
      if (reconnect) this.emit('reconnected', { type: 'reconnected', data: {} })
    })
    task.onMessage((res: any) => {
      let packet: WsPacket | null = null
      try {
        packet = typeof res.data === 'string' ? JSON.parse(res.data) : res.data
      } catch (err) {
        packet = null
      }
      if (!packet || !packet.type) return
      this.emit(packet.type, packet)
    })
    task.onClose(() => {
      this.opened = false
      this.connecting = false
      this.stopHeartbeat()
      this.scheduleReconnect()
    })
    task.onError(() => {
      this.opened = false
      this.connecting = false
      this.scheduleReconnect()
    })
  }

  private emit(type: string, packet: WsPacket) {
    const list = this.handlers[type] || []
    list.forEach((fn) => {
      try {
        fn(packet)
      } catch (err) {
        /* 页面监听异常不影响连接 */
      }
    })
  }

  private startHeartbeat() {
    this.stopHeartbeat()
    this.heartbeat = setInterval(() => {
      if (this.opened) this.send({ type: 'ping' })
    }, 25000)
  }

  private stopHeartbeat() {
    if (this.heartbeat) {
      clearInterval(this.heartbeat)
      this.heartbeat = null
    }
  }

  private scheduleReconnect() {
    if (this.manualClose || !getToken()) return
    if (this.reconnectTimer) return
    const delay = Math.min(15000, 1000 * Math.pow(2, this.attempt))
    this.attempt += 1
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null
      this.connecting = false
      this.opened = false
      this.connect()
    }, delay)
  }
}

export const chatSocket = new ChatSocket()

self.addEventListener("push", event => {
  event.waitUntil(self.registration.showNotification("Think2Act", {body:event.data.json().text}))
})
self.addEventListener("notificationclick", event => {
  event.notification.close()
  event.waitUntil(clients.openWindow("/dashboard"))
})

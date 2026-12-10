import UIKit
import Capacitor
import UserNotifications
import WebKit

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }

        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = MainViewController()
        window?.makeKeyAndVisible()

        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}

// 画面。部品（プラグイン）を読み込んだあとに、通知をタップしたときの受け手を入れ直す
// （通知の見張り役の部品が読み込み時に受け手を自分にするので、その前に立って記録してから渡す）
class MainViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        super.capacitorDidLoad()
        NotificationTap.shared.webView = webView
        NotificationTap.shared.install()
    }
}

// 通知をタップしたとき、そのニュース（通知の extra）を "alert-tapped" に書いておく。
// 画面は見張り役の takeTap でこれを受け取り、その国の画面に「通知のニュース」として出す（runners/news-alert.js）。
// アプリが閉じていた状態からタップしたときにも取りこぼさないよう、起動直後（AppDelegate）にも受け手になる。
final class NotificationTap: NSObject, UNUserNotificationCenterDelegate {
    static let shared = NotificationTap()
    private weak var next: UNUserNotificationCenterDelegate?
    // 画面（アプリを開いているときにタップされたら、すぐ画面に知らせる）
    weak var webView: WKWebView?

    func install() {
        let center = UNUserNotificationCenter.current()
        if center.delegate !== self { next = center.delegate }
        center.delegate = self
    }

    func userNotificationCenter(_ center: UNUserNotificationCenter,
                                didReceive response: UNNotificationResponse,
                                withCompletionHandler completionHandler: @escaping () -> Void) {
        let info = response.notification.request.content.userInfo
        if let extra = info["cap_extra"] as? [String: Any],
           JSONSerialization.isValidJSONObject(extra),
           let data = try? JSONSerialization.data(withJSONObject: extra),
           let json = String(data: data, encoding: .utf8) {
            UserDefaults.standard.set(json, forKey: "alert-tapped")
            // アプリが開いている・裏にあるときは、画面に直接「タップされた」と知らせる（app.js の whmNotificationTap）。
            // 閉じていたときは画面がまだないので、画面が起動時に "alert-tapped" を見に行く
            DispatchQueue.main.async { [weak self] in
                self?.webView?.evaluateJavaScript("window.whmNotificationTap && window.whmNotificationTap()", completionHandler: nil)
            }
        }
        if let next = next, next.responds(to: #selector(UNUserNotificationCenterDelegate.userNotificationCenter(_:didReceive:withCompletionHandler:))) {
            next.userNotificationCenter?(center, didReceive: response, withCompletionHandler: completionHandler)
        } else {
            completionHandler()
        }
    }

    // アプリを開いているあいだに届いた通知も、画面の上に出す
    func userNotificationCenter(_ center: UNUserNotificationCenter,
                                willPresent notification: UNNotification,
                                withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void) {
        if let next = next, next.responds(to: #selector(UNUserNotificationCenterDelegate.userNotificationCenter(_:willPresent:withCompletionHandler:))) {
            next.userNotificationCenter?(center, willPresent: notification, withCompletionHandler: completionHandler)
        } else {
            completionHandler([.banner, .list, .sound])
        }
    }
}

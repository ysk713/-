import UIKit
import Capacitor
import StoreKit

// アプリ内課金（買い切り）。必修は無料、ほかの分野はこの1つの商品を買うと使える。
// 支払い・Apple ID・パスワードは App Store（StoreKit）の画面だけが扱い、ページ（JS）には「買ったかどうか」と値段の表示だけを返す。
// App Store Connect で、この商品 ID の「非消耗型」の App 内課金を作っておくこと（kokushi-app/app-ios/README.md）。

@objc(KokushiStorePlugin)
public class KokushiStorePlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "KokushiStorePlugin"
    public let jsName = "KokushiStore"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "status", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "buy", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "restore", returnType: CAPPluginReturnPromise)
    ]

    static let productId = "io.github.ysk713.kokushi.full"
    private var updates: Task<Void, Never>?

    override public func load() {
        // ほかの端末での購入・返金・承認待ちだった購入の結果などを受け取る
        updates = Task.detached { [weak self] in
            for await result in Transaction.updates {
                guard case .verified(let t) = result else { continue }
                await t.finish()
                if t.productID == KokushiStorePlugin.productId {
                    let owned = await KokushiStorePlugin.owned()
                    self?.notifyListeners("change", data: ["owned": owned])
                }
            }
        }
    }

    deinit { updates?.cancel() }

    static func owned() async -> Bool {
        for await result in Transaction.currentEntitlements {
            if case .verified(let t) = result, t.productID == productId, t.revocationDate == nil {
                return true
            }
        }
        return false
    }

    @objc func status(_ call: CAPPluginCall) {
        Task {
            let owned = await KokushiStorePlugin.owned()
            var price = ""
            if let p = try? await Product.products(for: [KokushiStorePlugin.productId]).first {
                price = p.displayPrice
            }
            call.resolve(["owned": owned, "price": price])
        }
    }

    @objc func buy(_ call: CAPPluginCall) {
        Task {
            do {
                guard let p = try await Product.products(for: [KokushiStorePlugin.productId]).first else {
                    call.reject("商品の情報を App Store から受け取れませんでした")
                    return
                }
                let result = try await p.purchase()
                switch result {
                case .success(let verification):
                    if case .verified(let t) = verification {
                        await t.finish()
                        call.resolve(["owned": true])
                    } else {
                        call.reject("購入を確かめられませんでした")
                    }
                case .userCancelled:
                    call.resolve(["owned": false, "cancelled": true])
                case .pending:
                    call.resolve(["owned": false, "pending": true])
                @unknown default:
                    call.resolve(["owned": false])
                }
            } catch {
                call.reject(error.localizedDescription)
            }
        }
    }

    @objc func restore(_ call: CAPPluginCall) {
        Task {
            do {
                try await AppStore.sync()
            } catch {
                // 取り消し（Apple ID のサインインを閉じた）などのときも、手元の記録で答える
            }
            let owned = await KokushiStorePlugin.owned()
            call.resolve(["owned": owned])
        }
    }
}

// アプリの画面。Capacitor の画面に、上の KokushiStore を登録する
class MainViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(KokushiStorePlugin())
    }
}

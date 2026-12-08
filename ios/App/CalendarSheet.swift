import EventKit
import EventKitUI
import SwiftUI

/// Kalenderappens ruta "Ny händelse", ifylld med föreställningen. Användaren sparar själv; från iOS 17 behöver appen
/// ingen behörighet till kalendern för det här, eftersom rutan visas av systemet.
struct CalendarSheet: UIViewControllerRepresentable {
    let performance: Performance
    let house: House?
    let onDone: () -> Void

    /// Ungefärlig längd när huset inte anger sluttid. Användaren kan ändra i kalendern.
    private static let defaultLength: TimeInterval = 3 * 3600
    private static let store = EKEventStore()

    func makeCoordinator() -> Coordinator { Coordinator(onDone: onDone) }

    func makeUIViewController(context: Context) -> EKEventEditViewController {
        let p = performance
        let event = EKEvent(eventStore: CalendarSheet.store)
        let title = p.title(for: appLang)
        let houseName = house?.name(for: appLang) ?? ""
        event.title = houseName.isEmpty ? title : "\(title) – \(houseName)"
        let venue = p.venue(for: appLang)
        let city = cityLabel(p.city.isEmpty ? (house?.city ?? "") : p.city)
        var parts: [String] = []
        for (i, s) in [venue, houseName, city].enumerated() where !s.isEmpty && !parts.contains(s) {
            if i == 0 || !venue.localizedCaseInsensitiveContains(s) { parts.append(s) }
        }
        event.location = parts.joined(separator: ", ")
        let info = p.url(for: appLang)
        event.notes = [info, p.ticketUrl == info ? "" : p.ticketUrl].filter { !$0.isEmpty }.joined(separator: "\n")
        if let u = URL(string: info) { event.url = u }
        let zone = house?.zone ?? .current
        if let start = p.date.date(at: p.time, in: zone) {
            event.timeZone = zone
            event.startDate = start
            event.endDate = start.addingTimeInterval(CalendarSheet.defaultLength)
        } else {
            event.isAllDay = true
            let start = p.date.date(at: "00:00", in: .current) ?? Date()
            event.startDate = start
            event.endDate = start
        }
        let vc = EKEventEditViewController()
        vc.eventStore = CalendarSheet.store
        vc.event = event
        vc.editViewDelegate = context.coordinator
        return vc
    }

    func updateUIViewController(_ vc: EKEventEditViewController, context: Context) {}

    final class Coordinator: NSObject, EKEventEditViewDelegate {
        let onDone: () -> Void
        init(onDone: @escaping () -> Void) { self.onDone = onDone }
        func eventEditViewController(_ controller: EKEventEditViewController, didCompleteWith action: EKEventEditViewAction) {
            onDone()
        }
    }
}

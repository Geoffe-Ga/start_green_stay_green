import XCTest

@testable import wrist_timer

@MainActor
final class WristTimerTests: XCTestCase {
    func testGreetingNamesTheProject() {
        XCTAssertEqual(ContentView.greeting, "Hello from wrist-timer!")
    }

    func testContentViewBuilds() {
        XCTAssertNotNil(ContentView().body)
    }

    func testAppSceneBuilds() {
        XCTAssertNotNil(WristTimerApp().body)
    }
}
